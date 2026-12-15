# QuantTrust Contracts

Solidity contracts for QuantTrust. The MVP ships a single, minimal contract:

- `src/QuantTrustAuditAnchor.sol` — anchors a SHA-256 report digest plus an
  agent ID and UTC timestamp, behind an `onlyWriter` access control with an
  owner-rotatable writer.

Identity and permission state stay off-chain in the backend (see
`ARCHITECTURE.md`); only the audit commitment is anchored on-chain. This keeps
the on-chain surface small enough to review and keeps personal data off-chain.

## Layout

```
contracts/
├── foundry.toml
├── foundry.lock
├── lib/forge-std/          # git submodule
├── src/QuantTrustAuditAnchor.sol
└── test/QuantTrustAuditAnchor.t.sol
```

## Requirements

- [Foundry](https://book.getfoundry.sh/getting-started/installation) (`forge`).

## Run tests

```sh
# If the repo was cloned without submodules:
git submodule update --init --recursive

cd contracts
forge test
```

Last verified: **22 passed, 0 failed** (solc 0.8.24, `evm_version = "paris"`).

## Contract semantics

| Topic | Behaviour |
| --- | --- |
| Who can anchor | Only `writer`. The `owner` is **not** implicitly the writer. |
| Writer rotation | `owner` may call `setWriter`. The previous writer loses access immediately. |
| Zero addresses | `constructor(address(0))` and `setWriter(address(0))` revert with `ZeroAddress`. |
| Empty payload | `auditId`, `agentId` and `outputDigest` must all be non-zero (`ZeroAuditId`, `ZeroAgentId`, `ZeroDigest`). |
| Exact duplicate | Same `auditId` + `agentId` + `outputDigest` → no-op, no revert, **first timestamp wins**. |
| Conflict | Same `auditId` with a different `agentId` or `outputDigest` → reverts `ConflictingAudit`. |
| Immutability | An anchored record can never be modified or deleted. There is no admin override. |
| Events | `AuditAnchored(auditId indexed, agentId, outputDigest, timestamp)` is emitted only on the first successful anchor. |

Because a duplicate is a silent no-op, the backend must confirm success by
reading the record back (`getAudit` / `auditExists`), not by assuming that a
successful transaction means "newly written".

## Deterministic ID encoding (backend contract)

The backend derives the `bytes32` keys; the contract only stores them. The
encoding is exact and must match byte for byte:

```text
auditKey = keccak256(utf8_bytes("QuantTrust/audit/v1:" + audit_uuid))
agentKey = keccak256(utf8_bytes("QuantTrust/agent/v1:" + agent_uuid))
```

- `audit_uuid` / `agent_uuid` are the backend's canonical lowercase UUID
  strings (e.g. `6f1c2f9e-3f0b-4c55-9d2a-1b7c8e9f0a11`).
- The ASCII prefix, including the `:` separator, is part of the hashed bytes.
- No trailing newline, no JSON wrapper, no hex decoding of the UUID.
- `outputDigest` is the raw 32-byte SHA-256 digest of the canonical report JSON
  produced by the backend audit service (not hex text, not keccak256).

The domain prefixes prevent an audit key from ever colliding with an agent key
derived from the same UUID string.

## Evidence limits (must be stated in the demo)

An anchored entry proves that a specific address submitted a specific
commitment in a specific block. It does **not** prove that:

- the report content is correct or the AI agent did the claimed work;
- `timestamp` is truthful — it is asserted by the writer, so compare it with
  `block.timestamp` before trusting it;
- the writer's key is controlled by the organization it claims to represent.

A hash proves integrity against a known digest, nothing more.

## Compiler target

`solc 0.8.24` with `evm_version = "paris"`, optimizer enabled (200 runs).

The exact ME Network EVM revision is still unconfirmed
(`docs/ME_NETWORK_NOTES.md`), and the ME SDK demo ships Paris-compatible
bytecode, so `paris` is the conservative choice: it avoids the Shanghai `PUSH0`
opcode. Verified locally with `cast disassemble` on the deployed bytecode:
**0 `PUSH0` occurrences**. Re-verify against the live chain before deployment.

Deployed runtime size is 1,318 bytes, far below any plausible limit.

## Status

No deployment has been performed. `forge test` runs against the local Foundry
EVM only — it is **not** evidence of ME Network integration. Do not present it
as such.

Connection parameters are confirmed (EVM RPC
`https://beta-hub-8545.explorer-testnet.me`, chain ID `400`, gas ≈ 7 wei, so a
deployment costs ≈ 10^-12 MEC). Deployment is still blocked by:

1. test MEC in the dedicated test wallet (manual faucet claim);
2. no officially published `evmVersion` range — `paris` is a deliberate
   conservative choice whose acceptance is proven only by the first deployment;
3. unconfirmed `eth_getTransactionReceipt` / finality semantics on this chain;
4. unknown explorer transaction URL template (no links are generated until it
   is verified by hand).

See the integration gate in `docs/ME_NETWORK_NOTES.md`.
