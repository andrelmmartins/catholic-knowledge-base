#!/usr/bin/env python3
"""Collect Bible Ave Maria verses for authorized local research only.

This tool does not grant permission to reproduce or redistribute the translation.
The rights-holder's authorization must be obtained before using it.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

BASE_URL = "https://www.bibliacatolica.com.br/"
VERSION = "biblia-ave-maria"
VERSION_NAME = "Bíblia Ave Maria"
PUBLISHER = "Editora Ave-Maria"
SOURCE_NAME = "Bíblia Católica Online"
ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "cache" / "bible-ave-maria"
OUTPUT_DIR = ROOT / "data" / "bible-ave-maria"
JSONL_PATH = OUTPUT_DIR / "bible.jsonl"
MANIFEST_PATH = OUTPUT_DIR / "manifest.json"
USER_AGENT = "CatholicKnowledgeBaseResearch/0.1 (polite educational retrieval)"
BOOK_PATH_RE = re.compile(rf"/{VERSION}/([a-z0-9-]+)/1/?$", re.I)
CHAPTER_PATH_RE = re.compile(rf"/{VERSION}/([a-z0-9-]+)/(\d+)/?$", re.I)
VERSE_RE = re.compile(r"^(\d{1,3})\.\s*(.+)$")
FOOTER_MARKERS = (
    "todos os direitos reservados",
    "notas de rodapé",
    "versículos relacionados com",
    "leia a bíblia em um ano",
)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def cache_name(url: str) -> str:
    path = urlparse(url).path.strip("/").replace("/", "__")
    return re.sub(r"[^a-zA-Z0-9_.-]", "_", path) + ".html"


def fetch(client: httpx.Client, url: str, refresh: bool = False) -> str:
    path = CACHE_DIR / cache_name(url)
    if path.exists() and not refresh:
        return path.read_text(encoding="utf-8", errors="replace")

    response = client.get(url)
    response.raise_for_status()
    response.encoding = response.encoding or "utf-8"
    html = response.text
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    return html


def discover_books(index_html: str) -> list[dict[str, str]]:
    """Find the 73 Catholic-book links in the site's Bible navigation."""
    soup = BeautifulSoup(index_html, "html.parser")
    books: dict[str, dict[str, str]] = {}
    for anchor in soup.find_all("a", href=True):
        absolute = urljoin(BASE_URL, str(anchor["href"]))
        match = BOOK_PATH_RE.search(urlparse(absolute).path)
        if not match:
            continue
        slug = match.group(1)
        books.setdefault(slug, {
            "slug": slug,
            "name": anchor.get_text(" ", strip=True),
            "url": absolute,
        })
    return list(books.values())


def discover_chapters(book_html: str, slug: str) -> list[int]:
    soup = BeautifulSoup(book_html, "html.parser")
    chapters: set[int] = set()
    for anchor in soup.find_all("a", href=True):
        absolute = urljoin(BASE_URL, str(anchor["href"]))
        match = CHAPTER_PATH_RE.search(urlparse(absolute).path)
        if match and match.group(1) == slug:
            chapters.add(int(match.group(2)))
    return sorted(chapters)


def extract_verses(
    html: str,
    *,
    book_slug: str,
    book_name: str,
    testament: str,
    book_order: int,
    chapter: int,
    source_url: str,
) -> list[dict[str, object]]:
    """Extract numbered verse text from the chapter body, excluding notes and footer."""
    soup = BeautifulSoup(html, "html.parser")
    for element in soup(["script", "style", "noscript"]):
        element.decompose()

    lines = soup.get_text("\n", strip=True).splitlines()
    heading_index = next(
        (i for i, line in enumerate(lines) if re.search(rf",\s*{chapter}\s*$", line)),
        None,
    )
    if heading_index is None:
        raise ValueError(f"Could not locate chapter heading for {book_name} {chapter}")

    verses: list[dict[str, object]] = []
    current_number: int | None = None
    current_parts: list[str] = []

    def save_current() -> None:
        if current_number is None:
            return
        text = re.sub(r"\s+", " ", " ".join(current_parts)).strip()
        if not text:
            return
        verses.append({
            "id": f"bible-ave-maria-{book_slug}-{chapter}-{current_number}",
            "source": "bible",
            "translation": VERSION_NAME,
            "publisher": PUBLISHER,
            "language": "pt",
            "testament": testament,
            "book": book_name,
            "book_id": book_slug,
            "book_order": book_order,
            "chapter": chapter,
            "verse": current_number,
            "reference": f"{book_name} {chapter}:{current_number}",
            "text": text,
            "source_url": source_url,
        })

    for raw_line in lines[heading_index + 1:]:
        line = raw_line.strip()
        lowered = line.casefold()
        if any(marker in lowered for marker in FOOTER_MARKERS):
            break
        match = VERSE_RE.match(line)
        if match:
            save_current()
            current_number = int(match.group(1))
            current_parts = [match.group(2)]
        elif current_number is not None and line:
            # Some verses wrap across multiple HTML text nodes.
            current_parts.append(line)

    save_current()
    if not verses:
        raise ValueError(f"No verses found for {book_name} {chapter}; inspect the source markup")
    return verses


def read_existing() -> dict[str, dict[str, object]]:
    records: dict[str, dict[str, object]] = {}
    if not JSONL_PATH.exists():
        return records
    for line in JSONL_PATH.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        key = f"{item['book_id']}:{item['chapter']}:{item['verse']}"
        records[key] = item
    return records


def write_outputs(records: dict[str, dict[str, object]], pages_processed: list[str]) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ordered = sorted(
        records.values(),
        key=lambda item: (int(item["book_order"]), int(item["chapter"]), int(item["verse"])),
    )
    JSONL_PATH.write_text(
        "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in ordered),
        encoding="utf-8",
    )
    manifest = {
        "source": SOURCE_NAME,
        "source_url": BASE_URL,
        "translation": VERSION_NAME,
        "publisher": PUBLISHER,
        "language": "pt",
        "last_fetched_at": now_iso(),
        "verse_count": len(ordered),
        "chapter_count_processed": len(pages_processed),
        "pages_processed": pages_processed,
        "license": {
            "status": "permission_not_confirmed",
            "redistribution": "prohibited_without_rights_holder_authorization",
            "note": "Local extraction is not a license. Obtain written authorization before collecting, storing, or redistributing the full translation.",
        },
        "output": "bible.jsonl",
    }
    MANIFEST_PATH.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list", action="store_true", help="List books and chapter URLs without extracting verse text.")
    mode.add_argument("--all", action="store_true", help="Collect all chapters (requires rights-holder authorization).")
    mode.add_argument("--book", help="Book slug, e.g. genesis (requires --chapter).")
    parser.add_argument("--chapter", type=int, help="Chapter number; must be used with --book.")
    parser.add_argument("--limit", type=int, help="Limit the number of chapters processed (useful for a small authorized test).")
    parser.add_argument("--delay", type=float, default=1.0, help="Seconds between network requests.")
    parser.add_argument("--refresh", action="store_true", help="Ignore cached HTML and fetch pages again.")
    parser.add_argument(
        "--confirm-permission",
        action="store_true",
        help="Confirm that you have written authorization for the intended use of the Ave Maria translation.",
    )
    args = parser.parse_args()

    if args.book and not args.chapter:
        parser.error("--book requires --chapter")
    if args.chapter and not args.book:
        parser.error("--chapter requires --book")
    if args.chapter is not None and args.chapter < 1:
        parser.error("--chapter must be greater than zero")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be greater than zero")
    if args.delay < 0:
        parser.error("--delay cannot be negative")
    if not args.confirm_permission:
        parser.error(
            "Collection is disabled until you obtain written authorization. "
            "After authorization, pass --confirm-permission."
        )

    headers = {"User-Agent": USER_AGENT}
    timeout = httpx.Timeout(30.0, connect=15.0)
    with httpx.Client(headers=headers, timeout=timeout, follow_redirects=True) as client:
        index_html = fetch(client, BASE_URL, args.refresh)
        books = discover_books(index_html)
        if not books:
            raise SystemExit("No Bible Ave Maria books found; inspect the site's navigation.")

        if args.list:
            for book in books:
                book_html = fetch(client, book["url"], args.refresh)
                chapters = discover_chapters(book_html, book["slug"])
                print(f"{book['name']} ({book['slug']}): {len(chapters)} chapters")
                for number in chapters:
                    print(f"  {BASE_URL}{VERSION}/{book['slug']}/{number}/")
            return 0

        if args.book:
            selected_books = [book for book in books if book["slug"] == args.book]
            if not selected_books:
                parser.error(f"Unknown book slug: {args.book}")
            book = selected_books[0]
            chapters_to_process = [(book, args.chapter)]
        else:
            chapters_to_process: list[tuple[dict[str, str], int]] = []
            for book in books:
                book_html = fetch(client, book["url"], args.refresh)
                chapters_to_process.extend(
                    (book, number) for number in discover_chapters(book_html, book["slug"])
                )

        if args.limit:
            chapters_to_process = chapters_to_process[:args.limit]
        records = read_existing()
        processed: list[str] = []
        for index, (book, chapter) in enumerate(chapters_to_process, start=1):
            url = f"{BASE_URL}{VERSION}/{book['slug']}/{chapter}/"
            print(f"[{index}/{len(chapters_to_process)}] {book['name']} {chapter}")
            html = fetch(client, url, args.refresh)
            testament = "old" if books.index(book) < 46 else "new"
            extracted = extract_verses(
                html,
                book_slug=book["slug"],
                book_name=book["name"],
                testament=testament,
                book_order=books.index(book) + 1,
                chapter=chapter,
                source_url=url,
            )
            for item in extracted:
                key = f"{item['book_id']}:{item['chapter']}:{item['verse']}"
                records[key] = item
            processed.append(url)
            if index < len(chapters_to_process):
                time.sleep(args.delay)

        write_outputs(records, processed)
        print(f"Saved {len(records)} verses to {JSONL_PATH}")
        print(f"Processed {len(processed)} chapters.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
