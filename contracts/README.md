# QuantTrust Contracts

Solidity contracts for QuantTrust. The MVP ships a single, minimal contract:

- `src/QuantTrustAuditAnchor.sol` — anchors a SHA-256 report digest plus an
  agent ID and UTC timestamp, behind an `onlyWriter` access control with an
  owner-rotatable writer.

## Layout

```
contracts/
├── foundry.toml
├── src/QuantTrustAuditAnchor.sol
└── test/QuantTrustAuditAnchor.t.sol
```

## Requirements

- [Foundry](https://book.getfoundry.sh/getting-started/installation) (`forge`).

## Run tests

```sh
forge test
```

## Design notes

- **Data minimization:** only `bytes32` identifiers and a `uint64` timestamp are
  stored/emitted. No report content or personal data ever touches the chain.
- **Access control:** only the configured `writer` may anchor; the `owner` may
  rotate the writer without redeploying.
- **Idempotency:** an exact duplicate anchor (same audit ID, agent ID and
  digest) is a no-op. Conflicting data for the same audit ID reverts.
- **Deterministic ID encoding** (implemented in the backend, not the contract):

  ```text
  auditKey = keccak256(utf8("QuantTrust/audit/v1:" + audit_uuid))
  agentKey = keccak256(utf8("QuantTrust/agent/v1:" + agent_uuid))
  ```

  where `audit_uuid` / `agent_uuid` are the backend's canonical UUID strings.
  The backend must use exactly this encoding when computing `bytes32` keys and
  when reading back records, or anchors will not match.

- **Compiler target:** `solc 0.8.24` with `evm_version = "paris"`. The exact ME
  Network EVM revision is unconfirmed; `paris` avoids the Shanghai `PUSH0`
  opcode. Re-verify against the live chain before deployment
  (`docs/ME_NETWORK_NOTES.md`).

## Status

No deployment has been performed. Do not treat `forge test` (local EVM) as
evidence of ME Network integration.
