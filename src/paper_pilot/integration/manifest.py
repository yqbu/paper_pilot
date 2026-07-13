from __future__ import annotations

import hmac
import json
import uuid
from pathlib import Path
from typing import Any

from jsonschema.exceptions import ValidationError

from paper_pilot.integration.atomic import AtomicJsonWriter
from paper_pilot.integration.builders import utc_now
from paper_pilot.integration.errors import IntegrationExportError
from paper_pilot.integration.hashing import content_hash, inventory_revision
from paper_pilot.integration.models import PROVIDER_ID, SCHEMA_VERSION, provider_version
from paper_pilot.integration.schema import validate_payload

CAPABILITIES = [
    "daily-recommendations",
    "weekly-opportunities",
    "stable-paper-identity",
    "file-snapshot",
    "conditional-content-hash",
]


class IntegrationManifestStore:
    def __init__(
        self,
        data_dir: str | Path,
        *,
        writer: AtomicJsonWriter | None = None,
        provider_version_value: str | None = None,
    ) -> None:
        self.data_dir = Path(data_dir)
        self.integration_dir = self.data_dir / "integration"
        self.manifest_path = self.integration_dir / "manifest.json"
        self.writer = writer or AtomicJsonWriter()
        self.provider_version = provider_version_value or provider_version()

    def write_manifest(self, *, generated_at: str | None = None) -> Path:
        payload = self.build_manifest(generated_at=generated_at)
        return self.writer.write(
            self.manifest_path,
            payload,
            validator=lambda value: validate_payload("manifest", value),
        )

    def build_manifest(self, *, generated_at: str | None = None) -> dict[str, Any]:
        instance_id = self._load_or_create_instance_id()
        inventory, daily_dates, weekly_periods = self._load_inventory()
        revision = inventory_revision(inventory)
        payload: dict[str, Any] = {
            "providerId": PROVIDER_ID,
            "providerVersion": self.provider_version,
            "schemaVersion": SCHEMA_VERSION,
            "instanceId": instance_id,
            "revision": revision,
            "generatedAt": generated_at or utc_now(),
            "contentHash": "",
            "latestDailyDate": max(daily_dates, default=None),
            "latestWeeklyPeriod": max(weekly_periods, default=None),
            "capabilities": list(CAPABILITIES),
            "dailySnapshotPattern": "v1/daily/{date}.json",
            "weeklySnapshotPattern": "v1/weekly/{period}.json",
        }
        payload["contentHash"] = content_hash(payload, snapshot=False)
        validate_payload("manifest", payload)
        return payload

    def _load_or_create_instance_id(self) -> str:
        if not self.manifest_path.exists():
            return str(uuid.uuid4())
        try:
            payload = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            validate_payload("manifest", payload)
            _require_matching_content_hash(payload, snapshot=False, path=self.manifest_path)
            return str(payload["instanceId"])
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValidationError) as exc:
            raise IntegrationExportError(f"现有 Integration Manifest 无效: {exc}") from exc

    def _load_inventory(self) -> tuple[list[tuple[str, str]], list[str], list[str]]:
        entries: list[tuple[str, str]] = []
        daily_dates: list[str] = []
        weekly_periods: list[str] = []
        for schema_name, directory, periods in (
            ("daily", self.integration_dir / "v1" / "daily", daily_dates),
            ("weekly", self.integration_dir / "v1" / "weekly", weekly_periods),
        ):
            if not directory.exists():
                continue
            for path in sorted(directory.glob("*.json")):
                try:
                    payload = json.loads(path.read_text(encoding="utf-8"))
                    validate_payload(schema_name, payload)
                    _require_matching_content_hash(payload, snapshot=True, path=path)
                    digest = str(payload["meta"]["contentHash"])
                except (OSError, json.JSONDecodeError, KeyError, TypeError, ValidationError) as exc:
                    raise IntegrationExportError(f"Integration Snapshot 无效: {path}: {exc}") from exc
                relative_path = path.relative_to(self.integration_dir).as_posix()
                entries.append((relative_path, digest))
                periods.append(path.stem)
        return entries, daily_dates, weekly_periods


def _require_matching_content_hash(payload: dict[str, Any], *, snapshot: bool, path: Path) -> None:
    stored = str(payload["meta"]["contentHash"] if snapshot else payload["contentHash"])
    calculated = content_hash(payload, snapshot=snapshot)
    if not hmac.compare_digest(stored, calculated):
        raise IntegrationExportError(f"Integration contentHash 不匹配: {path}")
