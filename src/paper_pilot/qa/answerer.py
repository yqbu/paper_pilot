from __future__ import annotations

from pathlib import Path
from typing import Protocol

from paper_pilot.retriever.base import RetrievedChunk, Retriever


class ChatClient(Protocol):
    def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
        ...


class PaperAnswerer:
    def __init__(self, llm: ChatClient, retriever: Retriever) -> None:
        self.llm = llm
        self.retriever = retriever

    def answer(self, text_path: str | Path, question: str, web_results: list[str] | None = None) -> str:
        chunks = self.retriever.search(text_path, question, limit=5)
        return self._answer_from_chunks(chunks, question, web_results)

    def answer_many(
        self,
        text_paths: list[str | Path],
        question: str,
        web_results: list[str] | None = None,
        chunks_per_file: int = 3,
        limit: int = 5,
    ) -> str:
        chunks: list[RetrievedChunk] = []
        for text_path in text_paths:
            chunks.extend(self.retriever.search(text_path, question, limit=chunks_per_file))
        ranked = sorted(chunks, key=lambda chunk: chunk.score, reverse=True)
        return self._answer_from_chunks(ranked[:limit], question, web_results)

    def _answer_from_chunks(
        self,
        chunks: list[RetrievedChunk],
        question: str,
        web_results: list[str] | None = None,
    ) -> str:
        context = "\n\n".join(
            f"[论文片段 {chunk.index}, source={chunk.source}, score={chunk.score:.2f}]\n{chunk.text}"
            for chunk in chunks
        )
        web_context = "\n".join(web_results or [])
        system_prompt = _load_prompt("answer_question.md")
        user_prompt = (
            f"# 问题\n\n{question}\n\n"
            f"# 论文相关片段\n\n{context or '没有检索到相关论文片段.'}\n\n"
            f"# 外部资料\n\n{web_context or '未使用外部资料.'}\n"
        )
        answer = self.llm.chat(system_prompt, user_prompt).strip()
        sources = _format_sources(chunks)
        if not sources:
            return answer
        if not answer:
            return sources
        return f"{answer}\n\n{sources}"


def _load_prompt(name: str) -> str:
    path = Path(__file__).resolve().parents[1] / "prompts" / name
    return path.read_text(encoding="utf-8")


def _format_sources(chunks: list[RetrievedChunk], limit: int = 3) -> str:
    if not chunks:
        return ""
    lines = ["Sources:"]
    for chunk in chunks[:limit]:
        lines.append(f"- [chunk {chunk.index}] {chunk.source} | {_excerpt(chunk.text)}")
    return "\n".join(lines)


def _excerpt(text: str, max_length: int = 220) -> str:
    normalized = " ".join(text.split())
    if len(normalized) <= max_length:
        return normalized
    return f"{normalized[: max_length - 3].rstrip()}..."
