from __future__ import annotations

from datetime import date

import pytest

from paper_pilot.integration.hashing import content_hash, inventory_revision
from paper_pilot.integration.identity import iso_week_for_date, normalize_arxiv_id, parse_date, parse_iso_week


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("arXiv:2607.00001v2", "2607.00001"),
        ("https://arxiv.org/abs/2607.00001v3", "2607.00001"),
        ("https://arxiv.org/pdf/2607.00001v2.pdf?download=1", "2607.00001"),
        ("cs/9901001v1", "cs/9901001"),
    ],
)
def test_normalize_arxiv_id(raw: str, expected: str) -> None:
    assert normalize_arxiv_id(raw) == expected


def test_normalize_arxiv_id_rejects_empty_value() -> None:
    with pytest.raises(ValueError, match="arXiv ID"):
        normalize_arxiv_id("  ")


def test_parse_date_requires_canonical_iso_format() -> None:
    assert parse_date("2026-07-02") == date(2026, 7, 2)
    with pytest.raises(ValueError, match="无效日期"):
        parse_date("2026-7-2")


def test_iso_week_uses_monday_and_sunday_across_year_boundary() -> None:
    period = parse_iso_week("2026-W01")
    assert period.start.isoformat() == "2025-12-29"
    assert period.end.isoformat() == "2026-01-04"
    assert iso_week_for_date(date(2025, 12, 31)).period == "2026-W01"


def test_generated_at_and_snapshot_meta_do_not_change_content_hash() -> None:
    first = {
        "meta": {
            "generatedAt": "2026-07-13T00:00:00Z",
            "contentHash": "sha256:old",
            "revision": "sha256:old",
        },
        "date": "2026-07-02",
    }
    second = {
        "meta": {
            "generatedAt": "2026-07-14T00:00:00Z",
            "contentHash": "sha256:new",
            "revision": "sha256:new",
        },
        "date": "2026-07-02",
    }
    assert content_hash(first, snapshot=True) == content_hash(second, snapshot=True)


def test_inventory_revision_is_stable_and_changes_with_snapshot_hash() -> None:
    first = inventory_revision([("v1/daily/2026-07-02.json", "sha256:a")])
    reordered = inventory_revision([("v1/daily/2026-07-02.json", "sha256:a")])
    changed = inventory_revision([("v1/daily/2026-07-02.json", "sha256:b")])
    assert first == reordered
    assert first != changed
