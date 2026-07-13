from __future__ import annotations

import re
from datetime import datetime, timezone

from paper_pilot.papers.models import Paper

ARXIV_ID_PATTERN = re.compile(r"(?:arXiv:|arxiv\.org/(?:abs|pdf)/)(\d{4}\.\d{4,5}(?:v\d+)?)", re.IGNORECASE)
FIELD_PATTERN = re.compile(
    r"^(Title|Authors|Abstract|Date|Categories|Comments|Journal-ref|Report-no|DOI):\s*(.*)$",
    re.IGNORECASE,
)
CAPTURE_FIELDS = {"title", "authors", "abstract"}


def parse_arxiv_email(text: str, source_email_id: str) -> list[Paper]:
    matches = list(ARXIV_ID_PATTERN.finditer(text))
    papers: list[Paper] = []
    for index, match in enumerate(matches):
        block_end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        block = text[match.start() : block_end]
        arxiv_id = match.group(1)
        fields = _extract_fields(block)
        title = fields.get("title", "").strip()
        abstract = fields.get("abstract", "").strip() or _extract_daily_abstract(block)
        if not title or not abstract:
            continue
        authors = _split_authors(fields.get("authors", ""))
        papers.append(
            Paper(
                arxiv_id=arxiv_id,
                title=title,
                authors=authors,
                abstract=abstract,
                arxiv_url=f"https://arxiv.org/abs/{arxiv_id}",
                pdf_url=f"https://arxiv.org/pdf/{arxiv_id}",
                source_email_id=source_email_id,
                ingested_at=datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
            )
        )
    return papers


def _extract_fields(block: str) -> dict[str, str]:
    fields: dict[str, list[str]] = {}
    current: str | None = None
    for raw_line in block.splitlines():
        line = raw_line.strip()
        if not line:
            current = None if current != "abstract" else current
            continue
        match = FIELD_PATTERN.match(line)
        if match:
            field_name = match.group(1).lower()
            current = field_name if field_name in CAPTURE_FIELDS else None
            if current:
                fields.setdefault(current, []).append(match.group(2).strip())
            continue
        if current:
            fields.setdefault(current, []).append(line)
    return {name: " ".join(parts).strip() for name, parts in fields.items()}


def _extract_daily_abstract(block: str) -> str:
    lines = block.splitlines()
    marker_indexes = [index for index, line in enumerate(lines) if _is_backslash_marker(line)]
    candidate_markers = marker_indexes[1:] if len(marker_indexes) > 1 else marker_indexes
    for marker_index in candidate_markers:
        collected: list[str] = []
        for raw_line in lines[marker_index + 1 :]:
            line = raw_line.strip()
            if not line:
                continue
            if _is_backslash_link(line) or line.startswith("http") or set(line) == {"-"}:
                break
            if FIELD_PATTERN.match(line):
                break
            collected.append(line)
        if collected:
            return " ".join(collected)
    return ""


def _is_backslash_marker(line: str) -> bool:
    stripped = line.strip()
    return bool(stripped) and set(stripped) == {"\\"}


def _is_backslash_link(line: str) -> bool:
    stripped = line.strip()
    return stripped.startswith("\\") and "(" in stripped


def _split_authors(value: str) -> list[str]:
    if not value.strip():
        return []
    normalized = value.replace(" and ", ", ")
    return [author.strip() for author in normalized.split(",") if author.strip()]
