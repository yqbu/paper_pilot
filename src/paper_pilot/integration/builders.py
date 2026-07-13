from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from paper_pilot.integration.hashing import canonical_json, content_hash
from paper_pilot.integration.identity import iter_dates, normalize_arxiv_id, parse_date, parse_iso_week
from paper_pilot.integration.models import (
    PROVIDER_ID,
    SCHEMA_VERSION,
    DailyStats,
    IntegrationReadingState,
    IntegrationRecommendation,
    SnapshotMeta,
    SourceRef,
    provider_version,
)
from paper_pilot.integration.schema import validate_payload
from paper_pilot.papers.models import Paper
from paper_pilot.papers.store import PaperStore
from paper_pilot.reading_state import ReadingStateItem, ReadingStateStore
from paper_pilot.recommendation.recommender import validate_recommendation_payload

EMPTY_HASH = f"sha256:{'0' * 64}"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class DailySnapshotBuilder:
    def __init__(self, data_dir: str | Path, provider_version_value: str | None = None) -> None:
        self.data_dir = Path(data_dir)
        self.provider_version = provider_version_value or provider_version()

    def build(self, date_value: str, *, generated_at: str | None = None) -> dict[str, Any]:
        actual_date = parse_date(date_value).isoformat()
        recommendations = self.build_business_recommendations(actual_date)
        stats = DailyStats(
            recommendationCount=len(recommendations),
            availableCount=sum(1 for item in recommendations if _is_available(item)),
            summarizedCount=sum(1 for item in recommendations if item["readingState"]["summarized"]),
            skippedCount=sum(1 for item in recommendations if item["readingState"]["skipped"]),
        )
        payload: dict[str, Any] = {
            "meta": SnapshotMeta(
                schemaVersion=SCHEMA_VERSION,
                providerId=PROVIDER_ID,
                providerVersion=self.provider_version,
                revision=EMPTY_HASH,
                generatedAt=generated_at or utc_now(),
                contentHash=EMPTY_HASH,
            ).to_dict(),
            "date": actual_date,
            "recommendations": recommendations,
            "stats": stats.to_dict(),
        }
        digest = content_hash(payload, snapshot=True)
        payload["meta"]["revision"] = digest
        payload["meta"]["contentHash"] = digest
        validate_payload("daily", payload)
        return payload

    def build_business_recommendations(self, date_value: str) -> list[dict[str, Any]]:
        actual_date = parse_date(date_value).isoformat()
        recommendation_items = self._load_recommendations(actual_date)
        papers = _papers_by_id(PaperStore(self.data_dir).load_by_date(actual_date))
        states = _states_by_id(ReadingStateStore(self.data_dir).load(actual_date))
        items = [
            _build_recommendation(item, actual_date, papers, states)
            for item in recommendation_items
        ]
        return sorted(items, key=lambda item: (item["rank"], item["arxivId"]))

    def _load_recommendations(self, date_value: str) -> list[dict[str, Any]]:
        path = self.data_dir / "recommendations" / f"{date_value}.json"
        if not path.exists():
            return []
        raw = json.loads(path.read_text(encoding="utf-8"))
        payload = validate_recommendation_payload(raw, expected_date=date_value)
        return list(payload["items"])


class WeeklySnapshotBuilder:
    def __init__(self, data_dir: str | Path, provider_version_value: str | None = None) -> None:
        self.daily_builder = DailySnapshotBuilder(data_dir, provider_version_value)
        self.provider_version = self.daily_builder.provider_version

    def build(self, period_value: str, *, generated_at: str | None = None) -> dict[str, Any]:
        period = parse_iso_week(period_value)
        candidates = [
            item
            for day in iter_dates(period.start, period.end)
            for item in self.daily_builder.build_business_recommendations(day.isoformat())
        ]
        opportunities = _deduplicate_opportunities(candidates)
        payload: dict[str, Any] = {
            "meta": SnapshotMeta(
                schemaVersion=SCHEMA_VERSION,
                providerId=PROVIDER_ID,
                providerVersion=self.provider_version,
                revision=EMPTY_HASH,
                generatedAt=generated_at or utc_now(),
                contentHash=EMPTY_HASH,
            ).to_dict(),
            "period": period.period,
            "startDate": period.start.isoformat(),
            "endDate": period.end.isoformat(),
            "availableCount": sum(1 for item in opportunities if _is_available(item)),
            "recommendationCount": len(opportunities),
            "opportunities": opportunities,
        }
        digest = content_hash(payload, snapshot=True)
        payload["meta"]["revision"] = digest
        payload["meta"]["contentHash"] = digest
        validate_payload("weekly", payload)
        return payload


def _papers_by_id(papers: list[Paper]) -> dict[str, Paper]:
    return {normalize_arxiv_id(paper.arxiv_id): paper for paper in papers}


def _states_by_id(states: dict[str, ReadingStateItem]) -> dict[str, ReadingStateItem]:
    return {normalize_arxiv_id(arxiv_id): state for arxiv_id, state in states.items()}


def _build_recommendation(
    item: dict[str, Any],
    date_value: str,
    papers: dict[str, Paper],
    states: dict[str, ReadingStateItem],
) -> dict[str, Any]:
    arxiv_id = normalize_arxiv_id(str(item["arxiv_id"]))
    paper = papers.get(arxiv_id)
    state = states.get(arxiv_id)
    reading_state = IntegrationReadingState(
        selected=state.selected if state is not None else False,
        summarized=state.summarized if state is not None else False,
        skipped=state.skipped if state is not None else False,
        feedbackAdded=state.feedback_added if state is not None else False,
        updatedAt=(state.updated_at or None) if state is not None else None,
    )
    recommendation = IntegrationRecommendation(
        arxivId=arxiv_id,
        title=paper.title if paper is not None else str(item.get("title", "")),
        authors=list(paper.authors) if paper is not None else [],
        rank=int(item["rank"]),
        recommendationLevel=str(item.get("recommendation_level", "unknown")),
        reason=str(item.get("reason", "")),
        preferenceRationale=(
            str(item["preference_rationale"])
            if item.get("preference_rationale") is not None
            else None
        ),
        arxivUrl=paper.arxiv_url if paper is not None and paper.arxiv_url else f"https://arxiv.org/abs/{arxiv_id}",
        pdfUrl=paper.pdf_url if paper is not None and paper.pdf_url else f"https://arxiv.org/pdf/{arxiv_id}",
        readingState=reading_state,
        sourceRef=SourceRef(providerId=PROVIDER_ID, arxivId=arxiv_id, date=date_value),
    )
    return recommendation.to_dict()


def _is_available(item: dict[str, Any]) -> bool:
    state = item["readingState"]
    return not state["summarized"] and not state["skipped"]


def _deduplicate_opportunities(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_id: dict[str, dict[str, Any]] = {}
    for candidate in candidates:
        arxiv_id = candidate["arxivId"]
        existing = by_id.get(arxiv_id)
        if existing is None or _is_better_candidate(candidate, existing):
            by_id[arxiv_id] = candidate
    return sorted(by_id.values(), key=lambda item: (item["rank"], item["arxivId"]))


def _is_better_candidate(candidate: dict[str, Any], existing: dict[str, Any]) -> bool:
    if candidate["rank"] != existing["rank"]:
        return candidate["rank"] < existing["rank"]
    candidate_date = candidate["sourceRef"]["date"]
    existing_date = existing["sourceRef"]["date"]
    if candidate_date != existing_date:
        return candidate_date > existing_date
    candidate_updated = candidate["readingState"]["updatedAt"] or ""
    existing_updated = existing["readingState"]["updatedAt"] or ""
    if candidate_updated != existing_updated:
        return candidate_updated > existing_updated
    return canonical_json(candidate) < canonical_json(existing)
