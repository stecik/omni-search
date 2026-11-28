import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit
from xml.etree import ElementTree

from bs4 import BeautifulSoup

from app import app

from library import Library
from providers import item, search_provider, UpstreamError


class ProviderTests(unittest.TestCase):
    def test_formats_and_language(self):
        text = item("webshare", "1", "Pohádky [CZ].epub", "https://webshare.cz/#/file/1")
        self.assertEqual((text["kind"], text["language"]), ("ebook", "cs"))
        self.assertEqual(item("webshare", "2", "Read aloud.m4b", "https://webshare.cz/#/file/2")["kind"], "audio")
        self.assertEqual(item("webshare", "3", "Film.mp4", "https://webshare.cz/#/file/3")["kind"], "video")

    def test_failed_source_has_own_status(self):
        with patch("providers.SEARCHERS", {"webshare": lambda *_: self.fail_source()}):
            rows, status = search_provider("webshare", "query", "ebook", 1)
        self.assertEqual(rows, [])
        self.assertEqual(status["status"], "error")

    @staticmethod
    def fail_source():
        raise UpstreamError("Nedostupné")


class VideoResultTests(unittest.TestCase):
    def test_fastshare_gallery_has_real_preview_and_video_fields(self):
        from providers import fastshare

        card = """
          <li class="search_item" data-file-url="https://fastshare.cloud/123/pohadka-cztit.avi">
          <img class="videoThumbnail" src="https://img.fastshare.cloud/upload/tn/202412/123_3.jpg?v=3">
          <span class="vn-res">HD</span>
          <div class="video_detail"><p><a>Pohádka CzTit avi</a></p>
          <span class="video_time">56:38</span><span class="video_time">1280x720</span>
          <span class="video_time pull-right">1.2GB</span></div></li>
        """
        with patch("providers.requests.Session") as session:
            get = session.return_value.__enter__.return_value.get
            get.side_effect = [
                Mock(content=b'<input id="search_token" value="token">', url="https://fastshare.cloud/"),
                Mock(content=card),
            ]
            rows, _, _ = fastshare("Pohádka", ("video",), 1)
        row, = rows
        self.assertEqual((row["name"], row["duration"], row["resolution"], row["quality"]),
                         ("Pohádka CzTit.avi", "56:38", "1280×720", "HD"))
        self.assertTrue(row["thumbnail"].endswith("123_3.jpg?v=3"))
        self.assertEqual(row["subtitle_languages"], ["cs"])
        self.assertIsNone(row["language"])
        status = {"source": "fastshare", "name": "FastShare", "status": "ok", "count": 1, "more": False}
        with patch("app.search_provider", return_value=(rows, status)), patch("app.save_results"):
            page = app.test_client().get("/?q=Povidka&kind=video&source=fastshare")
        preview = BeautifulSoup(page.data, "html.parser").select_one(".media-thumb")
        self.assertEqual(preview["data-backup-thumbnail"], row["thumbnail"].split("?")[0])

    def test_fastshare_details_parse_languages_in_separate_html_nodes(self):
        from providers import fastshare_video_details

        html = BeautifulSoup("""
            <div class="vf-resdur">Rozlišení: 1920x960<br>Délka: 01:33:25<br>
              <b>Audio stopy:</b> česky, anglicky<br><b>Titulky:</b> česky, slovensky<br>
            </div>
            <div class="vf-hd"><div class="icon-hd">Full HD</div></div>
            <div class="vf-tech-col"><b>Audio:</b><br>Kodek: DTS<br>Počet kanálů: 6<br>Layout: 5.1(side)</div>
        """, "html.parser")
        data = fastshare_video_details(html)
        self.assertEqual(data["audio_languages"], ["cs", "en"])
        self.assertEqual(data["subtitle_languages"], ["cs", "sk"])
        self.assertEqual(data["audio_tracks"][0]["Layout"], "5.1(side)")

    def test_thumbnail_is_inline_and_links_to_source(self):
        entry = item("youtube", "123456789ab", "Pohádka 4K", "https://www.youtube.com/watch?v=123456789ab",
                     ext="youtube", thumbnail="https://i.ytimg.com/vi/123456789ab/hqdefault.jpg", duration="56:11")
        status = {"source": "youtube", "name": "YouTube", "status": "ok", "count": 1, "more": False}
        with patch("app.search_provider", return_value=([entry], status)), patch("app.save_results"):
            page = app.test_client().get("/?q=Pohadka&kind=video&source=youtube")
        self.assertEqual(page.status_code, 200)
        soup = BeautifulSoup(page.data, "html.parser")
        preview = soup.select_one(".media-thumb")
        self.assertEqual(preview["href"], entry["url"])
        self.assertEqual(preview.img["src"], entry["thumbnail"])
        self.assertEqual(preview.select_one(".quality").get_text(strip=True), "4K")
        self.assertEqual(preview.select_one('.preview-stats [data-media="duration"]').get_text(strip=True), "56:11")
        self.assertIsNotNone(soup.select_one(".copy-entry"))
        self.assertIsNone(soup.select_one(".media-preview"))

    def test_file_extensions_fill_preview_slots_without_an_image(self):
        rows = [
            item("fastshare", "11", "Povídka.rar", "https://fastshare.cloud/11/povidka.rar"),
            item("fastshare", "12", "Povídka.mp3", "https://fastshare.cloud/12/povidka.mp3"),
            item("fastshare", "13", "Povídka.txt", "https://fastshare.cloud/13/povidka.txt"),
            item("fastshare", "14", "Povídka.mkv", "https://fastshare.cloud/14/povidka.mkv"),
        ]
        status = {"source": "fastshare", "name": "FastShare", "status": "ok", "count": len(rows), "more": False}
        with patch("app.search_provider", return_value=(rows, status)), patch("app.save_results"):
            page = app.test_client().get("/?q=Povidka&kind=all&source=fastshare")
        previews = BeautifulSoup(page.data, "html.parser").select(".media-thumb")
        self.assertEqual({preview.select_one(".preview-extension").get_text(strip=True) for preview in previews},
                         {"RAR", "MP3", "TXT", "MKV"})
        self.assertTrue(all(preview.img is None for preview in previews))

    def test_search_defaults_to_largest_and_keeps_size_unknown_last(self):
        rows = [
            item("edisk", "1", "A.mp4", "https://www.edisk.cz/stahni/1/a/", 100),
            item("edisk", "2", "B.mp4", "https://www.edisk.cz/stahni/2/b/", 900),
            item("edisk", "3", "C.mp4", "https://www.edisk.cz/stahni/3/c/"),
        ]
        status = {"source": "edisk", "name": "eDisk", "status": "ok", "count": len(rows), "more": False}
        with patch("app.search_provider", return_value=(rows, status)), patch("app.save_results"):
            client = app.test_client()
            data = client.get("/api/search?q=film&kind=video&source=edisk").get_json()
            explicit = client.get("/api/search?q=film&kind=video&source=edisk&sort=name_asc").get_json()
            selector = BeautifulSoup(client.get("/").data, "html.parser").select_one("#sort option[selected]")
        self.assertEqual(data["sort"], "size_desc")
        self.assertEqual([row["id"] for row in data["results"]], ["2", "1", "3"])
        self.assertEqual([row["id"] for row in explicit["results"]], ["1", "2", "3"])
        self.assertEqual(selector["value"], "size_desc")

    def test_fastshare_file_detail_has_a_validated_backup_image(self):
        from providers import fastshare_video_details

        prefix = "https://img.fastshare.cloud/upload/tn/202407/"
        soup = BeautifulSoup(f'<meta property="og:image" content="{prefix}123_7.jpg">', "html.parser")
        self.assertEqual(fastshare_video_details(soup)["thumbnail"], prefix + "123_7.jpg")
        soup.meta["content"] = "https://example.org/upload/tn/202407/123_7.jpg"
        self.assertIsNone(fastshare_video_details(soup)["thumbnail"])

    def test_webshare_metadata_uses_actual_audio_and_subtitles(self):
        xml = ElementTree.fromstring("""
            <response><length>3605</length><width>1920</width><height>960</height>
            <video><stream><format>H.264</format><fps>25</fps></stream></video>
            <audio><stream><format>DTS</format><channels>6</channels><language>ces</language></stream>
            <stream><language>eng</language></stream></audio>
            <subtitles><stream><language>slk</language></stream></subtitles></response>
        """)
        with patch("providers.webshare_request", return_value=xml):
            response = app.test_client().get("/api/media/webshare/abc123")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual((data["duration"], data["quality"], data["resolution"]), ("1:00:05", "Full HD", "1920×960"))
        self.assertEqual(data["audio_languages"], ["cs", "en"])
        self.assertEqual(data["subtitle_languages"], ["sk"])
        self.assertEqual(data["audio_tracks"][0]["Kanály"], "6")
        self.assertEqual(app.test_client().get("/api/media/fastshare/123?slug=..%2Ffile").status_code, 400)

    def test_suggestions_are_deduplicated_and_use_selected_sources(self):
        with patch("app.provider_suggestions", return_value=["Pohádka", "POHADKA", "Pohádka na dobrou noc"]) as fetch:
            response = app.test_client().get("/api/suggestions?q=pohad&source=fastshare")
        self.assertEqual(response.get_json()["suggestions"], ["Pohádka", "Pohádka na dobrou noc"])
        fetch.assert_called_once_with("fastshare", "pohad")


class LibraryTests(unittest.TestCase):
    def test_epub_candidate_and_ambiguous_language(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "metadata.db"
            conn = sqlite3.connect(db)
            conn.executescript("""
                CREATE TABLE books (id INTEGER, title TEXT);
                CREATE TABLE authors (id INTEGER, name TEXT);
                CREATE TABLE books_authors_link (book INTEGER, author INTEGER);
                CREATE TABLE languages (id INTEGER, lang_code TEXT);
                CREATE TABLE books_languages_link (book INTEGER, lang_code INTEGER);
                CREATE TABLE data (book INTEGER, format TEXT);
                INSERT INTO books VALUES (1, 'Dlouhá cesta'), (2, 'Dlouhá cesta');
                INSERT INTO authors VALUES (1, 'Jan Novák');
                INSERT INTO books_authors_link VALUES (1, 1), (2, 1);
                INSERT INTO languages VALUES (1, 'ces'), (2, 'eng');
                INSERT INTO books_languages_link VALUES (1, 1), (2, 2);
                INSERT INTO data VALUES (1, 'DOC'), (2, 'EPUB');
            """)
            conn.close()
            library = Library(db)
            entry = item("webshare", "1", "Jan Novak - Dlouha cesta [CZ].epub", "https://webshare.cz/#/file/1")
            self.assertEqual(library.match(entry)["status"], "epub_candidate")
            entry["language"] = None
            self.assertEqual(library.match(entry)["status"], "possible")
            entry["language"] = "en"
            self.assertEqual(library.match(entry)["status"], "owned")
class SearchApiTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_filters_select_multiple_sources_kinds_and_languages(self):
        selections = ("kind=audio&kind=video&language=cs&language=en"
                      "&source=edisk&source=fastshare&ext=mkv&sort=size_desc")
        batches = {
            "edisk": [
                item("edisk", "1", "Small [CZ].mkv", "https://www.edisk.cz/stahni/1/file", 200),
                item("edisk", "2", "Large [EN].mp4", "https://www.edisk.cz/stahni/2/file", 500),
            ],
            "fastshare": [
                item("fastshare", "3", "Large [EN].mkv", "https://fastshare.cloud/3/file", 300),
                item("fastshare", "4", "Unknown [CZ].mkv", "https://fastshare.cloud/4/file"),
                item("fastshare", "5", "Slovak [SK].mkv", "https://fastshare.cloud/5/file", 800),
            ],
        }

        def lookup(source, query, kinds, page):
            return batches.get(source, []), {"source": source, "more": True, "status": "ok"}

        with patch("app.search_provider", side_effect=lookup) as find, patch("app.save_results"):
            response = self.client.get(f"/api/search?q=movie&{selections}")
            self.assertEqual(response.status_code, 200)
            result = response.get_json()
            self.assertEqual([row["source"] for row in result["sources"]], ["edisk", "fastshare"])
            self.assertEqual(result["kind"], ["audio", "video"])
            self.assertEqual(result["language"], ["cs", "en"])
            self.assertEqual([row["id"] for row in result["results"]], ["3", "1", "4"])
            self.assertTrue(all(call.args[2] == ("audio", "video") for call in find.call_args_list))

            page = self.client.get(f"/?q=movie&{selections}")
            pagination = BeautifulSoup(page.data, "html.parser").select_one(".pagination a")
            preserved = parse_qs(urlsplit(pagination["href"]).query)
            self.assertEqual(preserved["source"], ["edisk", "fastshare"])
            self.assertEqual(preserved["kind"], ["audio", "video"])
            self.assertEqual(preserved["page"], ["2"])
            self.assertEqual(preserved["ext"], ["mkv"])
            self.assertEqual(preserved["sort"], ["size_desc"])

    def test_legacy_single_value_filters_remain_scalars(self):
        status = {"source": "edisk", "status": "ok", "more": False}
        with patch("app.search_provider", return_value=([], status)), patch("app.save_results"):
            result = self.client.get("/api/search?q=Carroll&kind=ebook&language=cs-en&source=edisk").get_json()
        self.assertEqual((result["kind"], result["language"], result["source"]), ("ebook", "cs-en", "edisk"))

    def test_youtube_audiobook_is_audio_and_has_watch_link(self):
        video = {"videoId": "123456789ab", "title": {"runs": [{"text": "Povídka – audiokniha CZ"}]}}
        contents = [{"itemSectionRenderer": {"contents": [{"videoRenderer": video}]}}]
        payload = {"contents": {"twoColumnSearchResultsRenderer": {
            "primaryContents": {"sectionListRenderer": {"contents": contents}},
        }}}
        with patch("providers.requests.get") as get, patch("app.save_results"):
            get.return_value.text = f"<script>var ytInitialData = {json.dumps(payload)};</script>"
            response = self.client.get("/api/search?q=Povidka&kind=audio&source=youtube")
            self.assertEqual(response.status_code, 200)
            row, = response.get_json()["results"]
        self.assertEqual((row["kind"], row["language"]), ("audio", "cs"))
        self.assertEqual(row["url"], "https://www.youtube.com/watch?v=123456789ab")
        self.assertIn("audiokniha", get.call_args_list[0].kwargs["params"]["search_query"])

    def test_rejects_unknown_filters(self):
        for query in ("source=edisk&source=typo", "kind=ebook&kind=typo", "sort=typo", "ext=typo"):
            with self.subTest(query=query):
                self.assertEqual(self.client.get(f"/api/search?q=movie&{query}").status_code, 400)

