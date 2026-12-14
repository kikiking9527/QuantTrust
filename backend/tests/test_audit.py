from app.audit import canonical_json, sha256_digest


def test_canonical_json_is_key_order_independent() -> None:
    a = {"b": 2, "a": 1}
    b = {"a": 1, "b": 2}
    assert canonical_json(a) == canonical_json(b)


def test_sha256_digest_is_reproducible() -> None:
    report = {"symbol": "QQQ", "signal": "neutral", "score": 0.42}
    first = sha256_digest(report)
    second = sha256_digest(dict(reversed(list(report.items()))))
    assert first == second
    assert len(first) == 64
