from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Iterable, Mapping
from typing import Any


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_digest(value: Any) -> str:
    encoded = canonical_json(value).encode("utf-8")
    return f"sha256:{hashlib.sha256(encoded).hexdigest()}"


def content_hash(payload: Mapping[str, Any], *, snapshot: bool) -> str:
    normalized = copy.deepcopy(dict(payload))
    if snapshot:
        meta = normalized.get("meta")
        if isinstance(meta, dict):
            meta.pop("generatedAt", None)
            meta.pop("contentHash", None)
            meta.pop("revision", None)
    else:
        normalized.pop("generatedAt", None)
        normalized.pop("contentHash", None)
    return sha256_digest(normalized)


def inventory_revision(entries: Iterable[tuple[str, str]]) -> str:
    inventory = [{"path": path, "contentHash": digest} for path, digest in sorted(entries)]
    return sha256_digest(inventory)
