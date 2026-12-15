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

**Deployed on the ME testnet** at
`0xeA9A5a50Ded88a110c0b12d6E6c8B161994c6E78` (deploy tx
`0x09435aa045c571629b992860db1a4696c3358f8c707aa7eb1da031940639dc7f`, block
5860977), and one audit digest has been anchored and read back (tx
`0xf5ec0e30bb5f564ba58a3fd259795920d5516822585b23a23a5a188bff6c32d7`). This is
the ME **testnet**: it may reset, so the address is ephemeral and must be
re-deployed if that happens. No mainnet deployment exists.

`forge test` runs against the local Foundry EVM only and is not ME Network
evidence by itself; the real deployment above is the ME evidence (recorded in
`docs/ME_NETWORK_NOTES.md`).
