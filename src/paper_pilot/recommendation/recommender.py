from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Protocol

from paper_pilot.memory.preference import PreferenceMemory
from paper_pilot.papers.models import Paper
from paper_pilot.papers.store import PaperStore


class ChatClient(Protocol):
    def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
        ...


class PaperRecommender:
    def __init__(
        self,
        store: PaperStore,
        memory: PreferenceMemory,
        llm: ChatClient,
        output_dir: str | Path,
    ) -> None:
        self.store = store
        self.memory = memory
        self.llm = llm
        self.output_dir = Path(output_dir)

    def recommend(self, date: str) -> Path:
        papers = self.store.load_by_date(date)
        preference = self.memory.read()
        system_prompt = _load_prompt("recommend.md")
        user_prompt = _build_recommendation_prompt(date, preference, papers)
        response = self.llm.chat(system_prompt, user_prompt)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        output_path = self.output_dir / f"{date}.md"
        json_path = self.output_dir / f"{date}.json"
        payload, parse_error = _structured_payload(date, response, papers)
        output_path.write_text(_build_markdown(date, payload, response, parse_error), encoding="utf-8")
        json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return output_path


def _build_recommendation_prompt(date: str, preference: str, papers: list[Paper]) -> str:
    paper_lines = []
    for index, paper in enumerate(papers, start=1):
        authors = ", ".join(paper.authors) if paper.authors else "Unknown"
        paper_lines.append(
            f"## {index}. {paper.title}\n"
            f"- arXiv ID: {paper.arxiv_id}\n"
            f"- Authors: {authors}\n"
            f"- URL: {paper.arxiv_url}\n"
            f"- Abstract: {paper.abstract}"
        )
    paper_text = "\n\n".join(paper_lines) if paper_lines else "本日期没有解析到论文."
    return (
        f"日期: {date}\n\n"
        "# 输出格式\n\n"
        "请只输出合法 JSON, 不要输出 Markdown 或代码围栏. JSON 结构必须为:\n"
        '{"date":"YYYY-MM-DD","items":[{"rank":1,"arxiv_id":"...","title":"...",'
        '"recommendation_level":"high|medium|low","reason":"...",'
        '"preference_rationale":"可选, 说明该推荐如何对应用户偏好"}]}\n'
        "`preference_rationale` 为可选字段, 有明确偏好依据时请填写.\n\n"
        "# 用户阅读偏好\n\n"
        f"{preference}\n\n"
        "# 候选论文\n\n"
        f"{paper_text}\n"
    )


def _structured_payload(date: str, response: str, papers: list[Paper]) -> tuple[dict[str, Any], str | None]:
    try:
        raw = json.loads(_strip_json_fence(response))
        return validate_recommendation_payload(raw, expected_date=date), None
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        fallback = [
            {
                "rank": index,
                "arxiv_id": paper.arxiv_id,
                "title": paper.title,
                "recommendation_level": "unknown",
                "reason": "LLM did not return parseable JSON. See Markdown recommendation output.",
            }
            for index, paper in enumerate(papers, start=1)
        ]
        return {"date": date, "items": fallback, "parse_error": str(exc)}, str(exc)


def validate_recommendation_payload(payload: Any, expected_date: str | None = None) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("推荐 JSON 必须是对象")
    if "date" not in payload:
        raise ValueError("推荐 JSON 缺少字段 date")
    date = payload["date"]
    if not isinstance(date, str):
        raise ValueError("date 必须是字符串")
    if not date.strip():
        raise ValueError("date 不能为空")
    if expected_date is not None and date != expected_date:
        raise ValueError(f"date 必须等于 {expected_date}")
    if "items" not in payload:
        raise ValueError("推荐 JSON 缺少字段 items")
    items = payload["items"]
    if not isinstance(items, list):
        raise ValueError("items 必须是数组")
    if not items:
        raise ValueError("items 不能为空")
    validated = dict(payload)
    validated["date"] = date
    validated["items"] = [_validate_recommendation_item(item, index) for index, item in enumerate(items)]
    return validated


def _validate_recommendation_item(item: Any, index: int) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise ValueError(f"items[{index}] 必须是对象")
    required_fields = ("rank", "arxiv_id", "title", "recommendation_level", "reason")
    for field in required_fields:
        if field not in item:
            raise ValueError(f"items[{index}] 缺少字段 {field}")
    rank = item["rank"]
    if type(rank) is not int:
        raise ValueError(f"items[{index}].rank 必须是整数")
    arxiv_id = _required_string(item, "arxiv_id", index)
    title = _required_string(item, "title", index)
    recommendation_level = _required_string(item, "recommendation_level", index)
    reason = _required_string(item, "reason", index)
    validated = {
        "rank": rank,
        "arxiv_id": arxiv_id,
        "title": title,
        "recommendation_level": recommendation_level,
        "reason": reason,
    }
    if "preference_rationale" in item:
        validated["preference_rationale"] = _required_string(item, "preference_rationale", index)
    return validated


def _required_string(item: dict[str, Any], field: str, index: int) -> str:
    value = item[field]
    if not isinstance(value, str):
        raise ValueError(f"items[{index}].{field} 必须是字符串")
    if not value.strip():
        raise ValueError(f"items[{index}].{field} 不能为空")
    return value


def _strip_json_fence(response: str) -> str:
    text = response.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def _build_markdown(date: str, payload: dict[str, Any], response: str, parse_error: str | None) -> str:
    if parse_error:
        return (
            f"# {date} 论文推荐\n\n"
            "推荐 JSON 解析失败, 已保留模型原始输出并写入 fallback JSON.\n\n"
            f"- 错误: {parse_error}\n\n"
            f"{response.strip()}\n"
        )
    lines = [f"# {date} 论文推荐", ""]
    for item in payload["items"]:
        lines.extend(
            [
                f"## {item['rank']}. {item['title']}",
                "",
                f"- arXiv ID: {item['arxiv_id']}",
                f"- 推荐等级: {item['recommendation_level']}",
                f"- 理由: {item['reason']}",
            ]
        )
        if item.get("preference_rationale"):
            lines.append(f"- 偏好依据: {item['preference_rationale']}")
        lines.append("")
    return "\n".join(lines)


def _load_prompt(name: str) -> str:
    path = Path(__file__).resolve().parents[1] / "prompts" / name
    return path.read_text(encoding="utf-8")
