from __future__ import annotations

import logging
from pathlib import Path

from paper_pilot.integration.errors import IntegrationError
from paper_pilot.integration.exporter import IntegrationExporter

logger = logging.getLogger(__name__)


def refresh_integration_safely(data_dir: str | Path, date: str, reason: str) -> None:
    try:
        IntegrationExporter(data_dir).export_date(date)
    except IntegrationError:
        logger.error(
            "Integration 刷新失败: date=%s reason=%s",
            date,
            reason,
            exc_info=True,
        )
