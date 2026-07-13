from __future__ import annotations

from email import policy
from email.parser import BytesParser
from pathlib import Path

from paper_pilot.email_sources.imap_source import _message_body


class ManualEmailSource:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def load(self) -> str:
        if self.path.suffix.lower() == ".eml":
            message = BytesParser(policy=policy.default).parsebytes(self.path.read_bytes())
            return _message_body(message)
        return self.path.read_text(encoding="utf-8")
