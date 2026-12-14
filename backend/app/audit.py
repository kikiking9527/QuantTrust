import json
import hashlib
from typing import Any


def canonical_json(payload: Any) -> bytes:
    """Deterministic JSON serialization used before hashing."""
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def sha256_digest(payload: Any) -> str:
    return hashlib.sha256(canonical_json(payload)).hexdigest()
