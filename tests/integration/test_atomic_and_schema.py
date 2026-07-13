from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from jsonschema.exceptions import ValidationError

from paper_pilot.integration.atomic import AtomicJsonWriter
from paper_pilot.integration.schema import validate_payload


def test_daily_schema_rejects_missing_recommendations() -> None:
    with pytest.raises(ValidationError):
        validate_payload("daily", {"meta": {}, "date": "2026-07-02", "stats": {}})


def test_atomic_writer_preserves_old_file_when_replace_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "snapshot.json"
    target.write_text('{"old": true}', encoding="utf-8")
    writer = AtomicJsonWriter()

    def fail_replace(source: str | Path, destination: str | Path) -> None:
        raise OSError("replace failed")

    monkeypatch.setattr(os, "replace", fail_replace)

    with pytest.raises(OSError, match="replace failed"):
        writer.write(target, {"new": True}, validator=lambda payload: None)

    assert json.loads(target.read_text(encoding="utf-8")) == {"old": True}
    assert list(tmp_path.glob("*.tmp")) == []


def test_atomic_writer_validates_round_tripped_json_before_replace(tmp_path: Path) -> None:
    target = tmp_path / "snapshot.json"
    observed: list[dict[str, object]] = []

    AtomicJsonWriter().write(target, {"title": "测试"}, validator=observed.append)

    assert observed == [{"title": "测试"}]
    assert json.loads(target.read_text(encoding="utf-8")) == {"title": "测试"}


def test_atomic_writer_preserves_old_file_when_validation_fails(tmp_path: Path) -> None:
    target = tmp_path / "snapshot.json"
    target.write_text('{"old": true}', encoding="utf-8")

    def reject_payload(payload: dict[str, object]) -> None:
        raise ValidationError("invalid snapshot")

    with pytest.raises(ValidationError, match="invalid snapshot"):
        AtomicJsonWriter().write(target, {"new": True}, validator=reject_payload)

    assert json.loads(target.read_text(encoding="utf-8")) == {"old": True}
