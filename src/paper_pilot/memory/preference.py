from __future__ import annotations

from pathlib import Path


DEFAULT_PREFERENCE = """# 阅读偏好

## 长期兴趣

- LLM Agent.
- RAG.
- Agent memory.
- Paper recommendation.

## 偏好论文类型

- 偏系统实现和实验分析.
- 喜欢有代码, benchmark 或真实应用场景的论文.

## 降权内容

- 纯理论证明.

## 最近关注

- 暂无.
"""


class PreferenceMemory:
    def __init__(self, memory_dir: str | Path) -> None:
        self.memory_dir = Path(memory_dir)
        self.path = self.memory_dir / "preference.md"

    def ensure_exists(self) -> Path:
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text(DEFAULT_PREFERENCE, encoding="utf-8")
        return self.path

    def read(self) -> str:
        self.ensure_exists()
        return self.path.read_text(encoding="utf-8")

    def write(self, content: str) -> None:
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.path.write_text(content, encoding="utf-8")
