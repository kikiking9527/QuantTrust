from app.chain import MockChainAdapter


def test_mock_adapter_is_clearly_labeled() -> None:
    adapter = MockChainAdapter()
    receipt = adapter.anchor_audit("audit-1", "agent-1", "digest", 123)
    assert receipt.is_mock is True
    assert receipt.status == "mock"
    assert receipt.tx_hash.startswith("MOCK-tx-")
    assert adapter.read_audit("audit-1")["output_digest"] == "digest"
