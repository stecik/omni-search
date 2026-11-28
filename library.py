import re
import sqlite3
from collections import defaultdict
from contextlib import closing

from providers import LANGUAGE_CODES, normalize


class Library:
    def __init__(self, path):
        self.index = defaultdict(list)
        self.count = 0
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=1.5)) as db:
            with db:
                db.execute("BEGIN")
                books = db.execute("SELECT id, title FROM books").fetchall()
                authors = grouped(db, "SELECT l.book, a.name FROM books_authors_link l JOIN authors a ON a.id = l.author")
                languages = grouped(db, "SELECT l.book, a.lang_code FROM books_languages_link l JOIN languages a ON a.id = l.lang_code")
                formats = grouped(db, "SELECT book, format FROM data")
        for ident, title in books:
            names = sorted(authors[ident])
            book = {"id": ident, "title": title, "authors": names, "formats": sorted(formats[ident]),
                    "languages": sorted({LANGUAGE_CODES.get(lang, lang) for lang in languages[ident]})}
            title_key = normalize(title)
            self.index[title_key].append((False, book))
            for author in names:
                author_key = normalize(author)
                self.index[f"{author_key} {title_key}"].append((True, book))
                self.index[f"{title_key} {author_key}"].append((True, book))
        self.count = len(books)

    def match(self, entry):
        if entry["kind"] != "ebook":
            return {"status": "not_applicable", "books": []}
        stem = re.sub(r"\.[^.]+$", "", entry["name"])
        stem = re.sub(r"[\[(]([a-z]{2,3})[\])]", lambda m: "" if m[1].lower() in LANGUAGE_CODES else m[0], stem, flags=re.I)
        key = normalize(stem)
        if entry["language"]:
            words = key.split()
            if words and LANGUAGE_CODES.get(words[-1]) == entry["language"]:
                key = " ".join(words[:-1])
        candidates = self.index.get(key, [])
        language = entry["language"]
        exact = [book for author_match, book in candidates if author_match and language and book["languages"] == [language]]
        if len(exact) == 1:
            book = exact[0]
            if entry["extension"] == "epub" and "EPUB" not in book["formats"]:
                return {"status": "epub_candidate", "books": exact}
            return {"status": "owned", "books": exact}
        if candidates:
            books = {book["id"]: book for _, book in candidates}
            return {"status": "possible", "books": list(books.values())[:5]}
        return {"status": "no_match", "books": []}


def grouped(db, query):
    values = defaultdict(set)
    for ident, value in db.execute(query):
        if value:
            values[ident].add(value)
    return values

