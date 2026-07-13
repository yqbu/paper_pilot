from __future__ import annotations

from typing import Protocol


class EmailSource(Protocol):
    def load(self) -> str:
        ...
