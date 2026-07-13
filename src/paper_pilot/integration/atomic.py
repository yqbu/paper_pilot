from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any, Callable


class AtomicJsonWriter:
    def write(
        self,
        target: str | Path,
        payload: dict[str, Any],
        validator: Callable[[dict[str, Any]], None],
    ) -> Path:
        target_path = Path(target)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=target_path.parent,
                prefix=f".{target_path.name}.",
                suffix=".tmp",
                delete=False,
            ) as handle:
                temp_path = Path(handle.name)
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            checked = json.loads(temp_path.read_text(encoding="utf-8"))
            validator(checked)
            os.replace(temp_path, target_path)
            return target_path
        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink()
