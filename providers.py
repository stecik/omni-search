import base64
import json
import re
import unicodedata
from urllib.parse import quote, unquote, urljoin, urlsplit
from xml.etree import ElementTree

import requests
from bs4 import BeautifulSoup

NAMES = {"webshare": "Webshare", "fastshare": "FastShare", "edisk": "eDisk", "datoid": "Datoid", "youtube": "YouTube"}
EBOOKS = ("epub", "azw3", "fb2", "mobi", "lit", "pdb", "djvu", "cbz", "cbr", "pdf", "docx", "odt", "doc", "rtf", "txt")
AUDIO = {"m4b", "mp3", "aac", "m4a", "ogg", "opus", "flac", "wav", "wma"}
VIDEO = {"mkv", "mp4", "avi", "mov", "m4v", "webm", "mpg", "mpeg", "ts", "m2ts", "wmv", "flv", "ogv", "3gp", "rmvb", "asf"}
ARCHIVES = {"zip", "rar", "7z", "tar", "gz"}
CONTENT_KINDS = ("ebook", "audio", "video")
FILE_EXTENSIONS = set(EBOOKS) | AUDIO | VIDEO | ARCHIVES | {"youtube"}
PREVIEW_ORIGINS = "https://img.webshare.cz https://img.fastshare.cloud https://img.fastshare.cz https://*.edisk.cz https://thumbs.datoid.com https://i.ytimg.com"
LANGUAGE_CODES = {"cs": "cs", "cz": "cs", "ces": "cs", "cze": "cs", "en": "en", "eng": "en",
                  "sk": "sk", "slk": "sk", "de": "de", "ger": "de", "pl": "pl", "fra": "fr",
                  "es": "es", "ru": "ru", "ita": "it"}
MEDIA_LANGUAGE_NAMES = {
    **LANGUAGE_CODES, "cesky": "cs", "cestina": "cs", "czech": "cs", "slovensky": "sk", "slovak": "sk",
    "anglicky": "en", "english": "en", "spanelsky": "es", "spanish": "es", "espanol": "es",
    "nemecky": "de", "german": "de", "polsky": "pl", "polish": "pl", "francouzsky": "fr", "french": "fr",
    "rusky": "ru", "russian": "ru", "italsky": "it", "italian": "it",
    "deu": "de", "spa": "es", "slo": "sk", "rus": "ru", "pol": "pl", "fre": "fr", "fr": "fr", "it": "it",
}
TIMEOUT = (4, 9)
DETAIL_TIMEOUT = (3, 5)
FASTSHARE_PAGE_SIZE = 32
YOUTUBE_PAGE_SIZE = 18
YOUTUBE_AUDIO_WORDS = re.compile(
    r"\b(?:audioknih\w*|audio book\w*|audiobook\w*|audiolibro\w*|"
    r"mluvene slovo|hovorene slovo|cte|cetba|rozhlasov\w* h\w*|dramatizace|"
    r"full cast|radio drama)\b"
)
YOUTUBE_LANGUAGE_WORDS = {
    "cs": re.compile(r"\b(?:cesky|cestina|czech|mluvene slovo|cetba)\b"),
    "en": re.compile(r"\b(?:english|unabridged)\b"),
    "es": re.compile(r"\b(?:espanol|castellano|spanish|audiolibro\w*)\b"),
    "sk": re.compile(r"\b(?:slovensky|slovencina|slovak|hovorene slovo)\b"),
}
FASTSHARE_USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36")


class UpstreamError(Exception):
    pass


def normalize(text):
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return " ".join(re.findall(r"[^\W_]+", "".join(c for c in decomposed if not unicodedata.combining(c))))


def size_bytes(value):
    raw = str(value or "").strip()
    if raw.isdecimal():
        return int(raw)
    match = re.fullmatch(r"([\d.,]+)\s*([kmgt]i?b|b)", raw, re.IGNORECASE)
    if match:
        number, unit = match.groups()
        try:
            return round(float(number.replace(",", ".")) * 1024 ** "bkmgt".index(unit[0].lower()))
        except (ValueError, OverflowError):
            pass
    return None


def detect_language(name):
    labels = set(re.findall(r"(?<![a-z])(?:cz|ces|cze|cs|en|eng|sk|slk|de|ger|pl|fra|es|ru|ita)(?![a-z])", normalize(name)))
    languages = {LANGUAGE_CODES[label] for label in labels}
    return next(iter(languages)) if len(languages) == 1 else None


def language_labels(value):
    return list(dict.fromkeys(
        MEDIA_LANGUAGE_NAMES[word]
        for word in normalize(value or "").split()
        if word in MEDIA_LANGUAGE_NAMES
    ))


def media_resolution(value):
    match = re.search(r"\b([1-9]\d{2,4})\s*[x×]\s*([1-9]\d{2,4})\b", value or "", re.I)
    return f"{match[1]}×{match[2]}" if match else None


def media_quality(resolution=None, label=None, name=""):
    qualities = {
        "8k": "8K", "4320p": "8K", "4k": "4K", "uhd": "4K", "2160p": "4K",
        "qhd": "QHD", "1440p": "QHD", "2k": "2K", "shd": "SHD",
        "full hd": "Full HD", "fullhd": "Full HD", "fhd": "Full HD", "1080p": "Full HD", "1080i": "Full HD",
        "hd": "HD", "720p": "HD", "sd": "SD", "480p": "SD", "576p": "SD",
    }
    explicit = qualities.get(normalize(label or ""))
    if explicit:
        return explicit
    if resolution:
        short, long = sorted(map(int, resolution.split("×")))
        for quality, short_edge, long_edge in (
            ("8K", 4320, 7680), ("4K", 2160, 3840), ("QHD", 1440, 2560),
            ("Full HD", 1080, 1920), ("HD", 720, 1280),
        ):
            if short >= short_edge or long >= long_edge:
                return quality
        return "SD"
    match = re.search(r"\b(?:full ?hd|4320p|2160p|1440p|1080[pi]|720p|576p|480p|[248]k|[sufq]?hd|sd)\b", normalize(name))
    return qualities.get(match[0]) if match else None


def subtitle_hints(name):
    text = normalize(name)
    matches = re.findall(r"\b(?:(cz|cs|sk|en|eng|es|de)\s*(?:titulky|tit|sub)|(?:titulky|subtitles|subs)\s+(cz|cs|sk|en|eng|es|de))\b", text)
    return list(dict.fromkeys(LANGUAGE_CODES[first or second] for first, second in matches))


def duration_text(seconds):
    if not str(seconds).isdecimal():
        return None
    hours, rest = divmod(int(seconds), 3600)
    minutes, remainder = divmod(rest, 60)
    return f"{hours}:{minutes:02}:{remainder:02}" if hours else f"{minutes}:{remainder:02}"


def fastshare_fields(node):
    if not node:
        return {}
    pieces = ("\n" if getattr(child, "name", None) == "br"
              else child.get_text(" ", strip=True) if getattr(child, "name", None) else str(child).strip()
              for child in node.children)
    return {key.strip(): value.strip() for line in " ".join(pieces).splitlines()
            for key, separator, value in [line.partition(":")] if separator and value.strip()}


def fastshare_video_details(soup):
    image = soup.select_one('meta[property="og:image"][content]')
    badge = soup.select_one(".vf-hd .icon-hd")
    fields = {normalize(key): value for key, value in fastshare_fields(soup.select_one(".vf-resdur")).items()}
    tracks = {"video": [], "audio": []}
    for col in soup.select(".vf-tech-col"):
        label = col.find("b")
        key = normalize(label.get_text()) if label else ""
        if key in tracks:
            track = fastshare_fields(col)
            if track:
                tracks[key].append(track)
    resolution = media_resolution(fields.get("rozliseni"))
    return {
        "thumbnail": preview_image("fastshare", image["content"] if image else None),
        "resolution": resolution, "quality": media_quality(resolution, badge.get_text(strip=True) if badge else None),
        "duration": fields.get("delka"),
        "audio_languages": language_labels(fields.get("audio stopy")),
        "subtitle_languages": language_labels(fields.get("titulky")),
        "video_tracks": tracks["video"], "audio_tracks": tracks["audio"],
    }


def webshare_video_details(root):
    def tracks(path, fields):
        return [
            {label: value for key, label in fields.items() if (value := stream.findtext(key))}
            for stream in root.findall(path)
        ]

    resolution = media_resolution(f'{root.findtext("width")}x{root.findtext("height")}')
    audio = root.findall("audio/stream")
    subtitles = root.findall("subtitles/stream") + root.findall("subtitle/stream") + root.findall("text/stream")
    return {
        "resolution": resolution, "quality": media_quality(resolution), "duration": duration_text(root.findtext("length")),
        "audio_languages": language_labels(" ".join(track.findtext("language") or "" for track in audio)),
        "subtitle_languages": language_labels(" ".join(track.findtext("language") or "" for track in subtitles)),
        "video_tracks": tracks("video/stream", {"format": "Kodek", "fps": "Snímky/s", "bitrate": "Datový tok (bps)"}),
        "audio_tracks": tracks("audio/stream", {"format": "Kodek", "channels": "Kanály", "bitrate": "Datový tok (bps)",
                                               "language": "Jazyk"}),
    }


def youtube_video_details(ident):
    response = requests.get("https://www.youtube.com/watch", params={"v": ident, "hl": "cs"},
                            timeout=DETAIL_TIMEOUT, allow_redirects=False,
                            headers={"User-Agent": FASTSHARE_USER_AGENT})
    response.raise_for_status()
    initial = re.search(r"\bytInitialPlayerResponse\s*=\s*", response.text)
    if not initial:
        return {}
    payload, _ = json.JSONDecoder().raw_decode(response.text, initial.end())
    formats = payload.get("streamingData", {})
    videos = [fmt for key in ("adaptiveFormats", "formats") for fmt in formats.get(key, [])
              if isinstance(fmt.get("width"), int) and isinstance(fmt.get("height"), int)]
    best = max(videos, key=lambda fmt: (fmt["width"] * fmt["height"], fmt.get("fps") or 0), default={})
    resolution = media_resolution(f'{best.get("width")}x{best.get("height")}')
    captions = payload.get("captions", {}).get("playerCaptionsTracklistRenderer", {}).get("captionTracks", [])
    audio = [fmt.get("audioTrack", {}).get("id", "").split(".")[0] for fmt in formats.get("adaptiveFormats", [])]
    video = {}
    if best.get("fps"):
        video["Snímky/s"] = str(best["fps"])
    if codec := re.search(r'codecs="([^"]+)"', best.get("mimeType", "")):
        video["Kodek"] = codec[1].split(",")[0].strip()
    return {
        "resolution": resolution, "quality": media_quality(resolution),
        "duration": duration_text(payload.get("videoDetails", {}).get("lengthSeconds")),
        "audio_languages": language_labels(" ".join(audio)),
        "subtitle_languages": language_labels(" ".join(track.get("languageCode", "") for track in captions)),
        "has_captions": bool(captions),
        "video_tracks": [video] if video else [],
    }


def video_details(source, ident, slug=""):
    if source == "webshare":
        return webshare_video_details(webshare_request("file_info", ident=ident))
    if source == "youtube":
        return youtube_video_details(ident)
    response = requests.get(f"https://fastshare.cloud/{ident}/{slug}", timeout=DETAIL_TIMEOUT,
                            allow_redirects=False, headers={"User-Agent": FASTSHARE_USER_AGENT})
    response.raise_for_status()
    return fastshare_video_details(BeautifulSoup(response.content, "html.parser"))


def provider_suggestions(source, query):
    if source == "fastshare":
        response = requests.get("https://fastshare.cloud/search.php", params={"term": query}, timeout=(1.5, 2.5),
                                headers={"User-Agent": FASTSHARE_USER_AGENT})
        response.raise_for_status()
        values = response.json()
    else:
        response = requests.get("https://suggestqueries.google.com/complete/search", timeout=(1.5, 2.5),
                                params={"client": "firefox", "ds": "yt", "q": query, "hl": "cs"})
        response.raise_for_status()
        values = response.json()[1]
    return values if isinstance(values, list) else []


def preview_image(source, value):
    if not isinstance(value, str):
        return None
    rules = {
        "webshare": r"https://img\.webshare\.cz/static/p/(?:[\w-]+/)*[\w-]+\.(?:jpg|jpeg|png|webp)",
        "fastshare": r"https://img\.fastshare\.(?:cloud|cz)/upload/tn/(?:[\w-]+/)*[\w-]+\.(?:jpg|jpeg|png|webp)(?:\?v=\d+)?",
        "edisk": r"https://(?:data\d+|www)\.edisk\.cz/(?:[\w-]+/)*images/previews/(?:[\w-]+/)*[\w-]+\.(?:jpg|jpeg|png|webp)",
        "datoid": r"https://thumbs\.datoid\.com/thumbnail/[\w-]+\.(?:jpg|jpeg|png|webp)",
        "youtube": r"https://i\.ytimg\.com/vi/[\w-]{11}/hqdefault\.jpg",
    }
    pattern = rules.get(source)
    return value if pattern and re.fullmatch(pattern, value, flags=re.ASCII | re.IGNORECASE) else None


def item(source, ident, name, link, size=None, ext=None, language=None, *,
         thumbnail=None, duration=None, resolution=None, quality=None, has_captions=False):
    if not isinstance(name, str) or not name.strip() or not link or not ident:
        return None
    extension = (ext or name.rpartition(".")[2]).strip(". ").lower()
    if extension in EBOOKS:
        kind = "ebook"
    elif extension in AUDIO:
        kind = "audio"
    elif extension in VIDEO or extension == "youtube":
        kind = "video"
    elif extension in ARCHIVES:
        kind = "archive"
    else:
        return None
    dubbed = re.search(r"\b(cz|cs|sk|en|eng|es|de)\s*(?:dabing|dab|dub)\b", normalize(name)) if kind == "video" else None
    safe_language = LANGUAGE_CODES.get(language) or (LANGUAGE_CODES[dubbed[1]] if dubbed else detect_language(name))
    subtitles = subtitle_hints(name) if kind == "video" else []
    if not (language or dubbed) and safe_language in subtitles:
        safe_language = None
    resolution = media_resolution(resolution) if kind == "video" else None
    return {
        "source": source, "id": str(ident), "name": name.strip(), "url": link,
        "size_bytes": size_bytes(size), "extension": extension, "kind": kind,
        "language": safe_language,
        "direct_supported": source == "webshare",
        "thumbnail": preview_image(source, thumbnail) if kind == "video" else None,
        "duration": duration if isinstance(duration, str) and len(duration) <= 24 else None,
        "resolution": resolution,
        "quality": media_quality(resolution, quality, name) if kind == "video" else None,
        "subtitle_languages": subtitles,
        "has_captions": has_captions,
    }


def webshare_request(method, **fields):
    response = requests.post(
        f"https://webshare.cz/api/{method}/", data=fields, timeout=TIMEOUT,
        headers={"Accept": "text/xml; charset=UTF-8"},
    )
    response.raise_for_status()
    xml = ElementTree.fromstring(response.content)
    if xml.findtext("status") != "OK":
        raise UpstreamError("Webshare požadavek odmítl.")
    return xml


def webshare(query, kinds, page):
    category_by_kind = {"ebook": ("docs", "archives", ""), "audio": ("audio", "archives"), "video": ("video", "archives")}
    categories = tuple(dict.fromkeys(category for kind in kinds for category in category_by_kind[kind]))
    hits = []
    more = False
    errors = 0
    for category in categories:
        try:
            offset = (page - 1) * 25
            root = webshare_request("search", what=query, limit=25, offset=offset, category=category)
        except (requests.RequestException, ElementTree.ParseError, UpstreamError):
            errors += 1
            continue
        more |= int(root.findtext("total") or 0) > offset + 25
        for match in root.findall("file"):
            ident = match.findtext("ident")
            if ident and re.fullmatch(r"[A-Za-z0-9]+", ident) and match.findtext("adult") != "1":
                hits.append(item("webshare", ident, match.findtext("name"),
                                 f"https://webshare.cz/#/file/{ident}", match.findtext("size"), match.findtext("type"),
                                 thumbnail=match.findtext("img")))
    if errors == len(categories):
        raise UpstreamError("Webshare nevrátil použitelnou odpověď.")
    return hits, more, bool(errors)


def direct_webshare(ident):
    link = webshare_request("file_link", ident=ident, download_type="file_download", force_https=1).findtext("link")
    if not link or urlsplit(link).scheme != "https" or not urlsplit(link).hostname:
        raise UpstreamError("Webshare přímý odkaz neposkytl.")
    return link


def edisk(query, _kinds, page):
    response = requests.get(
        "https://www.edisk.cz/api/v1/files/", timeout=TIMEOUT, headers={"Accept": "application/json"},
        params={"query": query, "sorting": "relevance", "limit": 32, "page": page},
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("status") != "success" or not isinstance(payload.get("data", {}).get("files"), list):
        raise UpstreamError("eDisk změnil formát výsledků.")
    data = payload["data"]
    hits = []
    for row in data["files"]:
        url = row.get("fullUrl", "")
        path = urlsplit(url)
        match = re.match(r"/stahni/([A-Za-z0-9]+)/", path.path)
        if path.hostname == "www.edisk.cz" and path.scheme == "https" and match:
            hits.append(item("edisk", match[1], row.get("filename"), url, row.get("fileSizeBytes"), row.get("extension"),
                             thumbnail=row.get("image_url"), duration=row.get("duration"),
                             quality=row.get("hd") if isinstance(row.get("hd"), str) else None))
    return hits, int(data["total"]) > page * int(data.get("perpage", 32)), False


def datoid(query, _kinds, page):
    slug = quote(re.sub(r"\s+", "-", query.lower()), safe="")
    suffix = f"/{page}" if page > 1 else ""
    response = requests.get(f"https://datoid.cz/s/{slug}{suffix}", timeout=TIMEOUT)
    response.raise_for_status()
    soup = BeautifulSoup(response.content, "html.parser")
    if not urlsplit(response.url).path.startswith("/s/") or not soup.select_one("form#search"):
        raise UpstreamError("Datoid nevrátil stránku s výsledky.")
    hits = []
    for label in soup.select(".filename"):
        anchor = label.find_parent("a", href=True)
        if not anchor:
            continue
        url = urljoin("https://datoid.cz/", anchor["href"])
        path = urlsplit(url)
        match = re.fullmatch(r"/([A-Za-z0-9]{5,12})/[^/]+/?", path.path)
        if path.hostname != "datoid.cz" or path.scheme != "https" or not match:
            continue
        extension = anchor.select_one(".thumb strong")
        if not extension:
            suffix = anchor.parent.select_one("span.suffix:not(.right)")
            extension = suffix
        size = anchor.select_one(".icon-size-white")
        img = anchor.select_one(".thumb img")
        flag = anchor.select_one(".suffix.right img")
        language = flag.get("src", "").rsplit("/", 1)[-1].split(".")[0] if flag else None
        hits.append(item("datoid", match[1], label.get_text(strip=True), url,
                         size.parent.get_text(strip=True) if size else None,
                         extension.get_text(strip=True) if extension else None, language,
                         thumbnail=img.get("src") if img else None))
    more = soup.select_one(".paging a.next[href], a.showmore[href]") is not None
    return hits, more, False


def fastshare(query, kinds, page):
    with requests.Session() as session:
        # FastShare serves the searchable variant to desktop browser user agents.
        session.headers["User-Agent"] = FASTSHARE_USER_AGENT
        home = session.get("https://fastshare.cloud/", params={"term": query}, timeout=TIMEOUT)
        home.raise_for_status()
        soup = BeautifulSoup(home.content, "html.parser")
        token = soup.select_one("#search_token[value]")
        if not token:
            raise UpstreamError("FastShare neotevřel veřejné hledání.")
        response = session.get(
            "https://fastshare.cloud/test2.php", timeout=TIMEOUT,
            headers={"X-Requested-With": "XMLHttpRequest", "Referer": home.url},
            params={"token": token["value"], "u": "", "term": base64.b64encode(query.encode()).decode(),
                    "search_purpose": 0, "search_resolution": 0, "plain_search": int("video" not in kinds),
                    "limit": 1 + (page - 1) * FASTSHARE_PAGE_SIZE, "order": 0, "type": "audio" if kinds == ("audio",) else "all",
                    "step": 4, "view": "cz"},
        )
        response.raise_for_status()
    soup = BeautifulSoup(response.content, "html.parser")
    hits = []
    count = 0
    for row in soup.select("li.search_item[data-file-url], li.search_plain_row table.search_plain tr"):
        if row.name == "li":
            anchor = row.select_one(".video_detail p a")
            size = row.select_one(".video_detail .video_time.pull-right")
            preview = row.select_one(".videoThumbnail, .video > a > img")
            badge = row.select_one(".vn-res")
            summary = " ".join(field.get_text(strip=True) for field in row.select(".video_detail .video_time"))
            link = row["data-file-url"]
        else:
            cells = row.find_all("td", recursive=False)
            if len(cells) < 2:
                continue
            anchor = cells[0].find("a", href=True)
            if not anchor:
                continue
            size = cells[1]
            summary = cells[3].get_text(" ", strip=True) if len(cells) > 3 else ""
            link = anchor["href"]
            preview = badge = None
        if not anchor:
            continue
        url = urljoin("https://fastshare.cloud/", link)
        path = urlsplit(url)
        match = re.fullmatch(r"/(\d+)/([^/]+)/?", path.path)
        if path.hostname not in {"fastshare.cloud", "fastshare.cz"} or path.scheme != "https" or not match:
            continue
        count += 1
        extension = unquote(match[2]).rpartition(".")[2]
        name = anchor.get_text(" ", strip=True)
        if name.lower().endswith(f" {extension.lower()}"):
            name = name[:-(len(extension) + 1)] + "." + extension
        duration = re.search(r"\b(?:\d{1,3}:)?\d{1,2}:\d{2}\b", summary)
        hits.append(item(
            "fastshare", match[1], name, url, size.get_text(strip=True) if size else None, extension,
            thumbnail=urljoin(url, preview["src"]) if preview and preview.has_attr("src") else None,
            duration=duration[0] if duration else None, resolution=summary,
            quality=badge.get_text(strip=True) if badge else None,
        ))
    if not count and not soup.select_one(".fs-search-empty"):
        raise UpstreamError("FastShare vrátil neočekávanou stránku.")
    return hits, count >= FASTSHARE_PAGE_SIZE, False


def youtube_text(value):
    return value.get("simpleText") or "".join(part.get("text", "") for part in value.get("runs", []))


def youtube_videos(query):
    response = requests.get(
        "https://www.youtube.com/results", params={"search_query": query, "hl": "cs", "gl": "CZ"},
        headers={"User-Agent": FASTSHARE_USER_AGENT, "Accept-Language": "cs,en;q=0.8"}, timeout=TIMEOUT,
    )
    response.raise_for_status()
    initial_data = re.search(r"\bytInitialData\s*=\s*", response.text)
    if not initial_data:
        raise UpstreamError("YouTube nevrátil veřejné výsledky hledání.")
    payload, _ = json.JSONDecoder().raw_decode(response.text, initial_data.end())
    contents = payload["contents"]["twoColumnSearchResultsRenderer"]["primaryContents"]["sectionListRenderer"]["contents"]
    for section in contents:
        for card in section.get("itemSectionRenderer", {}).get("contents", []):
            if "videoRenderer" in card:
                yield card["videoRenderer"]


def youtube(query, kinds, page):
    queries = []
    if "audio" in kinds:
        search_terms = [query] if YOUTUBE_AUDIO_WORDS.search(normalize(query)) else [
            f"{query} audiokniha", f"{query} audiobook", f"{query} audiolibro",
        ]
        queries.extend((term, "audio") for term in search_terms)
    if "video" in kinds and (query, "audio") not in queries:
        queries.append((query, "video"))
    if not queries:
        return [], False, False

    hits = {}
    errors = 0
    for term, kind in queries:
        try:
            videos = list(youtube_videos(term))
        except (requests.RequestException, UpstreamError, ValueError, KeyError, TypeError, AttributeError):
            errors += 1
            continue
        for video in videos:
            ident = video.get("videoId", "")
            title = youtube_text(video.get("title", {}))
            if not title or not re.fullmatch(r"[A-Za-z0-9_-]{11}", ident):
                continue
            snippets = (youtube_text(snippet.get("snippetText", {})) for snippet in video.get("detailedMetadataSnippets", []))
            description = normalize(" ".join([title, *snippets]))
            matches_audio = bool(YOUTUBE_AUDIO_WORDS.search(description))
            if kind == "audio" and not matches_audio:
                continue
            languages = [language for language, pattern in YOUTUBE_LANGUAGE_WORDS.items() if pattern.search(description)]
            badges = {badge.get("metadataBadgeRenderer", {}).get("label", "") for badge in video.get("badges", [])}
            quality = next((label for label in ("8K", "4K", "Full HD", "HD") if label in badges), None)
            row = item("youtube", ident, title, f"https://www.youtube.com/watch?v={ident}", ext="youtube",
                       language=languages[0] if len(languages) == 1 else None,
                       thumbnail=f"https://i.ytimg.com/vi/{ident}/hqdefault.jpg",
                       duration=youtube_text(video.get("lengthText", {})) or None,
                       quality=quality, has_captions=bool(badges & {"CC", "Titulky", "Subtitles"}))
            row["kind"] = "audio" if "audio" in kinds and matches_audio else "video"
            hits.setdefault(ident, row)
    if errors == len(queries):
        raise UpstreamError("YouTube nevrátil veřejné výsledky hledání.")
    offset = (page - 1) * YOUTUBE_PAGE_SIZE
    end = offset + YOUTUBE_PAGE_SIZE
    return list(hits.values())[offset:end], len(hits) > end, bool(errors)


SEARCHERS = {"webshare": webshare, "fastshare": fastshare, "edisk": edisk, "datoid": datoid, "youtube": youtube}


def search_provider(source, query, kind, page):
    result = {"source": source, "name": NAMES[source], "more": False, "count": 0}
    kinds = (kind,) if isinstance(kind, str) else tuple(kind)
    if "all" in kinds:
        kinds = CONTENT_KINDS
    try:
        rows, more, partial = SEARCHERS[source](query, kinds, page)
    except UpstreamError as error:
        return [], {**result, "status": "error", "detail": str(error)}
    except requests.Timeout:
        return [], {**result, "status": "error", "detail": "Zdroj neodpověděl včas."}
    except (requests.RequestException, ElementTree.ParseError, ValueError, KeyError, TypeError):
        return [], {**result, "status": "error", "detail": "Zdroj je nedostupný nebo vrátil neznámá data."}
    allowed = {*kinds, "archive"}
    unique = {row["id"]: row for row in rows if row and row["kind"] in allowed}
    return list(unique.values()), {**result, "status": "partial" if partial else "ok", "more": more, "count": len(unique)}
