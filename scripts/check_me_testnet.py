#!/usr/bin/env python3
"""Read-only ME Network EVM endpoint probe.

This script performs ONLY read-only JSON-RPC calls:
``eth_chainId``, ``net_version``, ``eth_blockNumber``, ``eth_gasPrice`` and
(optionally) ``eth_getCode``. It never signs, never broadcasts a transaction,
and never writes chain state.

Every value printed is an actual observation returned by the endpoint at probe
time. Observations are NOT official confirmation of network parameters: they
must be cross-checked against official documentation (``docs/ME_NETWORK_NOTES.md``)
before being recorded as CONFIRMED. Nothing here is fabricated or inferred.

The ME Hub RPC (Cosmos/CometBFT, port 26657) is NOT an EVM JSON-RPC endpoint and
must not be passed to this script. This script speaks only the EVM JSON-RPC
protocol (port 8545-style endpoints).

Usage:
    python scripts/check_me_testnet.py <rpc-url> [<rpc-url> ...] \
        [--expected-chain-id 2404] [--contract-address 0x...] [--json]

Environment fallbacks:
    QT_EVM_RPC_URL            RPC URL(s) if none given on the command line
    QT_EVM_CHAIN_ID           expected numeric chain id (optional)
    QT_EVM_CONTRACT_ADDRESS   contract address to check code presence (optional)
    QT_RPC_TIMEOUT_SECONDS    per-request timeout (default 10)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

DEFAULT_TIMEOUT = 10.0


def _rpc(url: str, method: str, params: list, timeout: float) -> object:
    """Make a single JSON-RPC call and return the ``result`` value."""
    payload = {
        "jsonrpc": "2.0",
        "method": method,
        "params": params,
        "id": 1,
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    if "error" in body:
        raise RuntimeError(f"JSON-RPC error: {body['error']}")
    return body.get("result")


def _to_int(value: object) -> int:
    if isinstance(value, str) and value.lower().startswith("0x"):
        return int(value, 16)
    return int(value)


def probe(
    url: str,
    timeout: float,
    expected_chain_id: int | None,
    contract_address: str | None,
) -> dict:
    """Run all read-only probes against one endpoint.

    Returns a dict with ``observations`` (list of dicts) and a ``summary``.
    The result never contains a fabricated value: a call that fails is recorded
    as ``unreachable``/``error`` rather than a made-up number.
    """
    observations: list[dict] = []

    def _call(label: str, method: str, params: list, fmt) -> None:
        try:
            result = _rpc(url, method, params, timeout)
            observations.append({"label": label, "status": "ok", "value": fmt(result)})
        except urllib.error.URLError as exc:
            observations.append(
                {"label": label, "status": "unreachable", "error": str(exc.reason)}
            )
        except Exception as exc:  # noqa: BLE001 - report, never fabricate
            observations.append(
                {"label": label, "status": "error", "error": type(exc).__name__}
            )

    def _chain_id_fmt(value: object) -> str:
        return f"{_to_int(value)} (0x{_to_int(value):x})"

    _call("eth_chainId", "eth_chainId", [], _chain_id_fmt)
    _call("net_version", "net_version", [], lambda v: str(v))
    _call("eth_blockNumber", "eth_blockNumber", [], _chain_id_fmt)
    _call("eth_gasPrice", "eth_gasPrice", [], _chain_id_fmt)
    if contract_address:
        _call(
            "eth_getCode",
            "eth_getCode",
            [contract_address, "latest"],
            lambda v: (v if v and v != "0x" else "0x (no code)"),
        )

    ok = sum(1 for o in observations if o["status"] == "ok")
    failed = sum(1 for o in observations if o["status"] != "ok")

    # Compare observed chain id against the expected value, if provided.
    chain_id_obs = next(
        (o for o in observations if o["label"] == "eth_chainId"), None
    )
    comparison = None
    if expected_chain_id is not None and chain_id_obs and chain_id_obs["status"] == "ok":
        observed = int(chain_id_obs["value"].split(" ")[0])
        comparison = {
            "expected": expected_chain_id,
            "observed": observed,
            "match": observed == expected_chain_id,
        }

    return {
        "url": url,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "observations": observations,
        "ok_count": ok,
        "failed_count": failed,
        "comparison": comparison,
    }


def _print_human(result: dict) -> None:
    print(f"Endpoint: {result['url']}")
    print(f"Timestamp: {result['timestamp']}")
    for obs in result["observations"]:
        if obs["status"] == "ok":
            print(f"  {obs['label']:<16} = {obs['value']}   [OBSERVED]")
        else:
            print(f"  {obs['label']:<16} {obs['status'].upper()}: {obs.get('error')}")
    if result["comparison"]:
        c = result["comparison"]
        verdict = "MATCH" if c["match"] else "MISMATCH"
        print(
            f"  expected chain id = {c['expected']}, observed = {c['observed']} -> {verdict}"
        )
    print(
        f"Summary: {result['ok_count']} read-only calls succeeded, "
        f"{result['failed_count']} failed."
    )


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rpc_urls", nargs="*", help="EVM JSON-RPC URL(s) to probe")
    parser.add_argument("--expected-chain-id", type=int, default=None)
    parser.add_argument("--contract-address", default=None)
    parser.add_argument("--json", action="store_true", help="emit JSON")
    parser.add_argument(
        "--timeout",
        type=float,
        default=float(os.environ.get("QT_RPC_TIMEOUT_SECONDS", DEFAULT_TIMEOUT)),
    )
    args = parser.parse_args(argv)

    urls = args.rpc_urls
    if not urls:
        env_urls = os.environ.get("QT_EVM_RPC_URL", "")
        urls = [u.strip() for u in env_urls.split(",") if u.strip()]

    expected = args.expected_chain_id
    if expected is None:
        env_expected = os.environ.get("QT_EVM_CHAIN_ID")
        if env_expected:
            expected = int(env_expected)

    contract = args.contract_address
    if contract is None:
        contract = os.environ.get("QT_EVM_CONTRACT_ADDRESS") or None

    if not urls:
        print("No RPC URL provided. Pass one as an argument or set QT_EVM_RPC_URL.",
              file=sys.stderr)
        return 2

    print("=== ME Network read-only EVM probe ===")
    print("READ-ONLY: no transaction is signed or broadcast; nothing is written.")
    print("Observations are not official confirmation — cross-check with docs.\n")

    results = [probe(u, args.timeout, expected, contract) for u in urls]

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for i, result in enumerate(results):
            if i:
                print()
            _print_human(result)

    # Non-zero exit if any endpoint had any failed call or a chain-id mismatch.
    any_failure = any(r["failed_count"] > 0 for r in results)
    any_mismatch = any(
        r["comparison"] and not r["comparison"]["match"] for r in results
    )
    return 1 if (any_failure or any_mismatch) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
