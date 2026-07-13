import json
from pathlib import Path

import pytest

from paper_pilot.cli import _load_recommendation_payload
from paper_pilot.memory.preference import PreferenceMemory
from paper_pilot.papers.models import Paper
from paper_pilot.papers.store import PaperStore
from paper_pilot.qa.answerer import PaperAnswerer
from paper_pilot.recommendation.recommender import PaperRecommender
from paper_pilot.retriever.file_search import FileSearchRetriever


class FakeLLM:
    def __init__(self, response: str) -> None:
        self.response = response
        self.calls: list[tuple[str, str]] = []

    def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
        self.calls.append((system_prompt, user_prompt))
        return self.response


def test_recommender_writes_markdown_recommendation(tmp_path: Path) -> None:
    store = PaperStore(tmp_path / "data")
    memory = PreferenceMemory(tmp_path / "memory")
    memory.write("# 阅读偏好\n\n- 喜欢 Agent memory.\n")
    paper = Paper(
        arxiv_id="2501.01234",
        title="Agent Memory Systems",
        authors=["Alice"],
        abstract="A paper about agent memory.",
        arxiv_url="https://arxiv.org/abs/2501.01234",
        pdf_url="https://arxiv.org/pdf/2501.01234",
        source_email_id="sample",
        ingested_at="2026-07-01T08:00:00+08:00",
    )
    store.save_many([paper], "2026-07-01")
    llm = FakeLLM("## 推荐\n\n- 2501.01234: 值得阅读.")
    recommender = PaperRecommender(store, memory, llm, tmp_path / "data" / "recommendations")

    output_path = recommender.recommend("2026-07-01")

    assert output_path.read_text(encoding="utf-8").startswith("# 2026-07-01 论文推荐")
    assert "2501.01234" in output_path.read_text(encoding="utf-8")
    payload = json.loads(output_path.with_suffix(".json").read_text(encoding="utf-8"))
    assert payload["items"][0]["arxiv_id"] == "2501.01234"
    assert payload["parse_error"]
    assert "Agent Memory Systems" in llm.calls[0][1]


def test_recommender_writes_structured_json_recommendation(tmp_path: Path) -> None:
    store = PaperStore(tmp_path / "data")
    memory = PreferenceMemory(tmp_path / "memory")
    memory.write("# Preference\n\n- Agent memory.\n")
    paper = Paper(
        arxiv_id="2501.01234",
        title="Agent Memory Systems",
        authors=["Alice"],
        abstract="A paper about agent memory.",
        arxiv_url="https://arxiv.org/abs/2501.01234",
        pdf_url="https://arxiv.org/pdf/2501.01234",
        source_email_id="sample",
        ingested_at="2026-07-01T08:00:00+08:00",
    )
    store.save_many([paper], "2026-07-01")
    llm = FakeLLM(
        json.dumps(
            {
                "date": "2026-07-01",
                "items": [
                    {
                        "rank": 1,
                        "arxiv_id": "2501.01234",
                        "title": "Agent Memory Systems",
                        "recommendation_level": "high",
                        "reason": "Matches agent memory preference.",
                        "preference_rationale": "User preference mentions Agent memory.",
                    }
                ]
            }
        )
    )
    recommender = PaperRecommender(store, memory, llm, tmp_path / "data" / "recommendations")

    output_path = recommender.recommend("2026-07-01")

    json_path = output_path.with_suffix(".json")
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["date"] == "2026-07-01"
    assert payload["items"] == [
        {
            "rank": 1,
            "arxiv_id": "2501.01234",
            "title": "Agent Memory Systems",
            "recommendation_level": "high",
            "reason": "Matches agent memory preference.",
            "preference_rationale": "User preference mentions Agent memory.",
        }
    ]
    assert "recommendation_level" in llm.calls[0][1]
    assert "preference_rationale" in llm.calls[0][1]
    assert "偏好依据: User preference mentions Agent memory." in output_path.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("payload", "expected_message"),
    [
        (
            {
                "items": [
                    {
                        "rank": 1,
                        "arxiv_id": "2501.01234",
                        "title": "Agent Memory Systems",
                        "recommendation_level": "high",
                        "reason": "Matches preference.",
                    }
                ],
            },
            "推荐 JSON 缺少字段 date",
        ),
        (
            {
                "date": "2026-07-01",
                "items": [
                    {
                        "rank": 1,
                        "arxiv_id": "2501.01234",
                        "title": "Agent Memory Systems",
                        "recommendation_level": "high",
                    }
                ],
            },
            "缺少字段 reason",
        ),
        ({"date": "2026-07-01", "items": []}, "items 不能为空"),
        (
            {
                "date": "2026-07-01",
                "items": [
                    {
                        "rank": "1",
                        "arxiv_id": "2501.01234",
                        "title": "Agent Memory Systems",
                        "recommendation_level": "high",
                        "reason": "Matches preference.",
                    }
                ],
            },
            "rank 必须是整数",
        ),
    ],
)
def test_load_recommendation_payload_reports_schema_errors(
    tmp_path: Path,
    payload: dict,
    expected_message: str,
) -> None:
    path = tmp_path / "2026-07-01.json"
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ValueError, match=expected_message):
        _load_recommendation_payload(path)


def test_answerer_uses_local_chunks_in_prompt(tmp_path: Path) -> None:
    text_path = tmp_path / "2501.01234.txt"
    text_path.write_text("Agent memory retrieves preference evidence before answering.", encoding="utf-8")
    llm = FakeLLM("它使用记忆检索用户偏好.")
    answerer = PaperAnswerer(llm, FileSearchRetriever(chunk_size=100))

    answer = answerer.answer(text_path, "它如何使用 memory?", web_results=[])

    assert answer.startswith("它使用记忆检索用户偏好.")
    assert "Sources:" in answer
    assert str(text_path) in answer
    assert "Agent memory retrieves preference evidence before answering." in answer
    assert "Agent memory retrieves" in llm.calls[0][1]
    assert "它如何使用 memory?" in llm.calls[0][1]


def test_answerer_sources_are_short_and_traceable(tmp_path: Path) -> None:
    text_path = tmp_path / "2607.00001.txt"
    text_path.write_text(
        "Retrieval augmented generation uses local evidence.\n\n"
        "Unrelated implementation details should not crowd the citation output.",
        encoding="utf-8",
    )
    llm = FakeLLM("It uses local evidence to ground the answer.")
    answerer = PaperAnswerer(llm, FileSearchRetriever(chunk_size=80))

    answer = answerer.answer(text_path, "What evidence grounds retrieval generation?", web_results=[])

    assert "It uses local evidence to ground the answer." in answer
    assert "Sources:" in answer
    assert f"- [chunk 0] {text_path}" in answer
    assert "Retrieval augmented generation uses local evidence." in answer


def test_answerer_can_answer_across_multiple_local_texts(tmp_path: Path) -> None:
    first_text_path = tmp_path / "2607.00001.txt"
    second_text_path = tmp_path / "2607.00002.txt"
    first_text_path.write_text("Retrieval agents ground answers in local evidence.", encoding="utf-8")
    second_text_path.write_text("Memory agents reuse local preference evidence.", encoding="utf-8")
    llm = FakeLLM("Both papers rely on local evidence.")
    answerer = PaperAnswerer(llm, FileSearchRetriever(chunk_size=100))

    answer = answerer.answer_many(
        [first_text_path, second_text_path],
        "How do retrieval agents use local evidence?",
        web_results=[],
    )

    assert "Both papers rely on local evidence." in answer
    assert "Sources:" in answer
    assert str(first_text_path) in answer
    assert str(second_text_path) in answer
    assert "Retrieval agents ground answers in local evidence." in answer
    assert "Memory agents reuse local preference evidence." in answer
    assert "Retrieval agents ground answers" in llm.calls[0][1]
    assert "Memory agents reuse local preference" in llm.calls[0][1]
