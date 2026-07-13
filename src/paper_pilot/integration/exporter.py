from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from jsonschema.exceptions import ValidationError

from paper_pilot.integration.atomic import AtomicJsonWriter
from paper_pilot.integration.builders import DailySnapshotBuilder, WeeklySnapshotBuilder
from paper_pilot.integration.errors import IntegrationError, IntegrationExportError
from paper_pilot.integration.identity import iso_week_for_date, parse_date, parse_iso_week
from paper_pilot.integration.manifest import IntegrationManifestStore
from paper_pilot.integration.models import provider_version
from paper_pilot.integration.schema import validate_payload


@dataclass(frozen=True)
class ExportResult:
    manifest_path: Path
    daily_path: Path | None = None
    weekly_path: Path | None = None


class IntegrationExporter:
    def __init__(
        self,
        data_dir: str | Path,
        *,
        writer: AtomicJsonWriter | None = None,
        provider_version_value: str | None = None,
    ) -> None:
        self.data_dir = Path(data_dir)
        self.integration_dir = self.data_dir / "integration"
        self.writer = writer or AtomicJsonWriter()
        actual_provider_version = provider_version_value or provider_version()
        self.daily_builder = DailySnapshotBuilder(self.data_dir, actual_provider_version)
        self.weekly_builder = WeeklySnapshotBuilder(self.data_dir, actual_provider_version)
        self.manifest_store = IntegrationManifestStore(
            self.data_dir,
            writer=self.writer,
            provider_version_value=actual_provider_version,
        )

    def export_date(self, date_value: str) -> ExportResult:
        try:
            actual_date = parse_date(date_value)
            period = iso_week_for_date(actual_date)
            daily_path = self._write_daily(actual_date.isoformat())
            weekly_path = self._write_weekly(period.period)
            manifest_path = self.manifest_store.write_manifest()
            return ExportResult(
                manifest_path=manifest_path,
                daily_path=daily_path,
                weekly_path=weekly_path,
            )
        except IntegrationError:
            raise
        except (OSError, ValueError, TypeError, json.JSONDecodeError, ValidationError) as exc:
            raise IntegrationExportError(str(exc)) from exc

    def export_week(self, period_value: str) -> ExportResult:
        try:
            period = parse_iso_week(period_value)
            weekly_path = self._write_weekly(period.period)
            manifest_path = self.manifest_store.write_manifest()
            return ExportResult(manifest_path=manifest_path, weekly_path=weekly_path)
        except IntegrationError:
            raise
        except (OSError, ValueError, TypeError, json.JSONDecodeError, ValidationError) as exc:
            raise IntegrationExportError(str(exc)) from exc

    def _write_daily(self, date_value: str) -> Path:
        payload = self.daily_builder.build(date_value)
        path = self.integration_dir / "v1" / "daily" / f"{date_value}.json"
        return self.writer.write(path, payload, validator=lambda value: validate_payload("daily", value))

    def _write_weekly(self, period_value: str) -> Path:
        payload = self.weekly_builder.build(period_value)
        path = self.integration_dir / "v1" / "weekly" / f"{period_value}.json"
        return self.writer.write(path, payload, validator=lambda value: validate_payload("weekly", value))
