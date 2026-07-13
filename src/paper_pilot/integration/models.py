from __future__ import annotations

from dataclasses import asdict, dataclass
from importlib.metadata import PackageNotFoundError, version
from typing import Any

PROVIDER_ID = "paper_pilot"
SCHEMA_VERSION = 1


def provider_version() -> str:
    try:
        return version("paper-pilot")
    except PackageNotFoundError:
        return "0.1.0"


@dataclass(frozen=True)
class SnapshotMeta:
    schemaVersion: int
    providerId: str
    providerVersion: str
    revision: str
    generatedAt: str
    contentHash: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class IntegrationReadingState:
    selected: bool
    summarized: bool
    skipped: bool
    feedbackAdded: bool
    updatedAt: str | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SourceRef:
    providerId: str
    arxivId: str
    date: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class IntegrationRecommendation:
    arxivId: str
    title: str
    authors: list[str]
    rank: int
    recommendationLevel: str
    reason: str
    preferenceRationale: str | None
    arxivUrl: str
    pdfUrl: str
    readingState: IntegrationReadingState
    sourceRef: SourceRef

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DailyStats:
    recommendationCount: int
    availableCount: int
    summarizedCount: int
    skippedCount: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
