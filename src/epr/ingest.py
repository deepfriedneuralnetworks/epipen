"""Thin source ingestion for `epr new` — deliberately not an ingestion stack.

Fetches one ref (arxiv link, generic URL, or local file) to raw text with a
provenance stub. The raw text is saved into the KB branch so the
quote-verbatim hard check can verify evidence against actual bytes; the
readable source record in sources/ is authored by the propose stage.
"""

from __future__ import annotations

import hashlib
import html
import html.parser
import json
import re
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .kb import sanitize_source_id

ARXIV = re.compile(
    r"(?:arxiv\.org/(?:abs|pdf)/|^arxiv:)"
    r"(?P<id>(?:\d{4}\.\d{4,5}|[A-Za-z.-]+/\d{7})(?:v\d+)?)"
)


@dataclass
class Ingested:
    source_id: str          # namespaced: arxiv:2307.08691 | url:<slug> | file:<name>
    ref: str                # what the user passed
    title: str
    raw_text: str
    retrieved_at: str       # ISO date, caller-supplied
    sha256: str


class _TextExtractor(html.parser.HTMLParser):
    SKIP = {"script", "style", "nav", "header", "footer"}

    def __init__(self):
        super().__init__()
        self.chunks: list[str] = []
        self.title = ""
        self._skip = 0
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        self._in_title = tag == "title"

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title and not self.title:
            self.title = data.strip()
        elif not self._skip and data.strip():
            self.chunks.append(data.strip())


def _fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "epistemic-prs/0.1"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8", errors="replace")


def ingest(ref: str, today: str) -> Ingested:
    """ref: arxiv URL/id, http(s) URL, or local file path."""
    m = ARXIV.search(ref)
    if m:
        requested_id = m.group("id")
        aid = re.sub(r"v\d+$", "", requested_id)
        # the arxiv export API returns title + abstract — enough grounding for
        # a review; full-text ingestion is deliberately out of scope
        xml = _fetch(f"https://export.arxiv.org/api/query?id_list={requested_id}")
        title = html.unescape(
            _between(xml, "<title>", "</title>", nth=2)) or f"arXiv:{aid}"
        abstract = html.unescape(
            _between(xml, "<summary>", "</summary>")) or ""
        text = f"{title}\n\n{re.sub(r'\s+', ' ', abstract).strip()}"
        return _make(f"arxiv:{aid}", ref, title, text, today)

    if ref.startswith(("http://", "https://")):
        parser = _TextExtractor()
        parser.feed(_fetch(ref))
        slug = re.sub(r"[^a-z0-9]+", "-", ref.split("//", 1)[1].lower()).strip("-")[:60]
        return _make(f"url:{slug}", ref, parser.title or ref,
                     "\n".join(parser.chunks), today)

    path = Path(ref).expanduser()
    if path.exists():
        if path.suffix.lower() == ".pdf":
            try:
                from pypdf import PdfReader
            except ImportError as e:
                raise RuntimeError("PDF ingestion needs: uv sync --extra pdf") from e
            text = "\n".join(p.extract_text() or "" for p in PdfReader(path).pages)
        else:
            text = path.read_text(errors="replace")
        return _make(f"file:{path.stem}", str(path), path.name, text, today)

    raise ValueError(f"cannot ingest ref: {ref!r} (not an arxiv id, URL, or existing file)")


def _between(text: str, a: str, b: str, nth: int = 1) -> str:
    parts = text.split(a)
    if len(parts) <= nth:
        return ""
    return parts[nth].split(b, 1)[0].strip()


def _make(source_id: str, ref: str, title: str, text: str, today: str) -> Ingested:
    return Ingested(source_id=source_id, ref=ref, title=title, raw_text=text,
                    retrieved_at=today,
                    sha256=hashlib.sha256(text.encode()).hexdigest())


def save_raw(work_kb: Path, ing: Ingested) -> Path:
    """Write raw text + provenance into the KB (on the PR branch)."""
    raw_dir = work_kb / "sources" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    stem = sanitize_source_id(ing.source_id)
    (raw_dir / f"{stem}.txt").write_text(ing.raw_text)
    (raw_dir / f"{stem}.provenance.json").write_text(json.dumps({
        "source_id": ing.source_id, "ref": ing.ref, "title": ing.title,
        "retrieved_at": ing.retrieved_at, "sha256": ing.sha256,
    }, indent=2, ensure_ascii=False))
    return raw_dir / f"{stem}.txt"
