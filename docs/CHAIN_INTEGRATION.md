# QuantTrust Chain Integration Design

Status: **Design proposal — connection parameters confirmed, live writes still
blocked by test-token funding and three unverified technical facts; see
`docs/ME_NETWORK_NOTES.md`.**

Date: **2026-12-15**

This document proposes a small, recoverable EVM audit-anchor workflow on top of
the current `ChainAdapter` abstraction. The testnet EVM RPC
(`https://beta-hub-8545.explorer-testnet.me`) and EVM chain ID (`400`) are
confirmed and the read-only adapter is exercised against them, but it does not
claim that a contract has been deployed or that a live transaction has been
tested.

## 1. Goals and boundaries

### Goals

- Preserve the current local `mock` adapter and its explicit `MOCK` labeling.
- Represent a real chain submission as pending until a successful receipt and
  readback are verified.
- Keep the report and personal data off-chain; put only deterministic IDs,
  digest, and minimal audit metadata on-chain.
- Make retries safe across API retries, worker restarts, and ambiguous RPC
  responses.
- Keep the database record recoverable when an RPC call fails or the process
  stops.
- Never claim `confirmed`, display an explorer link, or report a verified chain
  anchor without actual chain evidence.

### Non-goals for the first live Testnet slice

- On-chain identity and permission workflows.
- Mainnet support.
- Wallet signing in the browser.
- High availability or multi-region workers.
- General-purpose blockchain indexing.
- Treating a successful local verification as proof of truth, authorship, or
  correctness.

### Current implementation facts

- `backend/app/chain/base.py` defines synchronous `ChainAdapter` methods,
  including `anchor_audit(...) -> AnchorReceipt` and `read_audit(...)`.
- `AnchorReceipt` contains `tx_hash`, `event_ref`, `status`, and `is_mock`.
  Live statuses are `confirmed` and `already_anchored`; the mock status is
  `mock`.
- `backend/app/chain/mock.py` stores audit anchors only in process memory and
  returns `MOCK-`-prefixed identifiers.
- `backend/app/chain/me_network.py` is the live adapter. It validates the EVM
  numeric chain ID, reads anchors from the contract, and (only when explicitly
  enabled) signs and broadcasts `anchorAudit`. Identity and permission writes
  raise `ChainWriteNotImplemented` because that state stays off-chain by design.
- A live broadcast requires a contract address, a signer key **and**
  `QT_ALLOW_LIVE_CHAIN_WRITE=true`; otherwise `ChainWriteDisabled` is raised and
  nothing is sent. `chain_write_available` reports this capability, and the API
  status exposes it.
- `backend/app/services/audit.py` writes the audit and report, commits them,
  then anchors. A live anchor is labelled `confirmed` only after a mined
  receipt **and** a readback that matches the payload; any failure is `failed`,
  and a read-only deployment stays `offchain` because nothing was attempted.
  `verify()` re-reads the contract and reports `onchain_verified` separately
  from the local digest match.
- `AuditEvent.chain_status` is a free-form string with values `offchain`,
  `mock`, `confirmed`, and `failed`.
- `backend/app/schemas.py` restricts API status values to those four.
- `backend/app/database.py` has small SQLite column-backfill logic, not a
  versioned migration framework.
- `backend/app/routes.py` has `GET /api/audit/{audit_id}`,
  `POST /api/audit/{audit_id}/verify`, and
  `GET /api/agents/{agent_id}/audit`. The owner is the local demo owner, not
  production authentication.
- `frontend/` is the dashboard: it distinguishes `MOCK`, `OFF-CHAIN`,
  `CONFIRMED`, `FAILED` per record and shows the on-chain readback result
  separately from the local digest check.

## 2. ME Network adapter interface

### Design target

Retain `ChainAdapter` as the application boundary, but distinguish transaction
submission from transaction confirmation. A method that broadcasts cannot
truthfully return a final confirmed receipt immediately.

A minimal typed shape:

```python
@dataclass(frozen=True)
class AnchorSubmission:
    tx_hash: str
    status: Literal["pending"]
    is_mock: bool
    chain_id: int
    contract_address: str

@dataclass(frozen=True)
class AnchorObservation:
    status: Literal["pending", "confirmed", "failed", "unknown"]
    tx_hash: str | None
    block_number: int | None
    block_hash: str | None
    event_ref: str | None
    observed_digest: str | None
    error_code: str | None
```

Suggested adapter methods:

```python
class ChainAdapter(ABC):
    name: str
    is_mock: bool

    def submit_audit_anchor(
        self,
        audit_id: str,
        agent_id: str,
        output_digest: str,
        timestamp: int,
    ) -> AnchorSubmission: ...

    def get_transaction_observation(
        self, tx_hash: str
    ) -> AnchorObservation: ...

    def read_audit(self, audit_id: str) -> dict | None: ...

    def get_chain_id(self) -> int: ...
```

Keep existing agent/permission methods only if they are still needed by the
product. For the first real-chain milestone, implement only the audit anchor
path rather than turning every identity and permission operation live at once.

**Mock/live boundary on the interface.** The live-only methods
(`submit_audit_anchor`, `get_transaction_observation`, `get_chain_id`) and the
live-specific fields (`chain_id`, `contract_address`) belong to the live
adapter only. The mock adapter keeps the existing synchronous `anchor_audit`
path and must NOT implement `submit_audit_anchor`; it never fabricates a
`chain_id` or `contract_address`. This is why `AnchorSubmission` (live-only)
carries those fields while `MockChainAdapter` continues to return
`AnchorReceipt` with a `MOCK-`-prefixed hash and `is_mock=True`.

`read_audit` must query contract state or a verified contract event using the
configured ABI. It must not return data from an in-memory cache as if it were
chain evidence.

### ME adapter

Add `backend/app/chain/me_network.py` implementing `MEChainAdapter`. It must:

1. Connect only to an explicitly configured EVM JSON-RPC endpoint.
2. Check the observed numeric EVM chain ID against the explicitly configured
   expected numeric EVM chain ID before accepting reads or writes.
3. Validate contract address, ABI, and code presence before attempting writes.
4. Build the anchor call from deterministic identifiers, digest, and UTC
   timestamp.
5. Return a pending submission only after a real transaction hash is returned
   by the provider.
6. Read transaction receipt and contract state separately; do not equate
   "broadcast accepted" with "confirmed."
7. Raise typed adapter errors without exposing private keys or raw secret
   material.
8. Use bounded connection/read/write timeouts.

Use a Python EVM library only after the actual network parameters and protocol
are confirmed. `web3.py` is a plausible adapter library, but adding it is a
dependency decision that should be documented and tested. Keep library-specific
exceptions behind `ChainAdapter`; callers should receive stable typed errors
such as `RpcUnavailable`, `WrongChain`, `InsufficientFunds`, `NonceConflict`,
`TransactionReverted`, and `UnknownSubmissionOutcome`.

### Configuration

Add validated settings in `backend/app/config.py`, for example:

- `QT_CHAIN_ADAPTER`: `mock`, `me_network`, or `disabled`.
- `QT_EVM_RPC_URL`: EVM JSON-RPC endpoint, never a Hub RPC URL.
- `QT_EVM_CHAIN_ID`: expected numeric EVM chain ID.
- `QT_EVM_CONTRACT_ADDRESS`: deployed contract address for the selected
  environment.
- `QT_EVM_CONFIRMATIONS`: confirmation policy, selected only after official
  guidance.
- `QT_EVM_REQUEST_TIMEOUT_SECONDS`: bounded RPC request timeout.
- `QT_EVM_PENDING_TIMEOUT_SECONDS`: threshold for reconciliation, not proof of
  failure.
- `QT_EVM_MAX_RETRY_ATTEMPTS` and retry-backoff settings.
- `QT_EVM_GAS_LIMIT`: optional cap, only if validated against actual contract
  behavior.
- Fee fields appropriate to the confirmed network, such as legacy gas price or
  EIP-1559 fields; do not populate unsupported fields or guessed values.
- A signer source reference, not a value exposed in API configuration output.

At startup, `get_chain_adapter(settings)` should reject `me_network` unless all
required settings are present and valid. It should not silently fall back to
`mock`. A `me_network` configuration with missing or mismatched parameters
must fail closed.

**Startup validation note.** `get_chain_adapter` is currently lazily invoked,
and `chain_mode()` (in `backend/app/chain/__init__.py`) swallows adapter errors
and returns `disabled`. To actually "fail closed at startup", add an explicit
check in the FastAPI lifespan that validates the configured adapter and fails
fast on an invalid live configuration. Also widen `chain_mode()` and the related
types (`AgentRead.chain_mode`, `PermissionRead.chain_mode`, `/health`
`chain_available`) to include live statuses; otherwise a live configuration
will silently degrade to `offchain`, and those API types will reject live
values at serialization time.

### Key handling

- Use a dedicated test-only wallet for Testnet.
- Prefer an external signer/KMS or protected secret manager when available.
- For a local MVP, load the test key from an injected secret or a file outside
  the repository with restrictive filesystem permissions.
- Never commit the key, put it in SQLite, send it to the frontend, or include it
  in an exception, log, API response, screenshot, or settings dump.
- If an environment variable is used, treat it as a secret: do not log it or
  serialize settings wholesale. Use a secret-typed configuration field and
  redact its representation.
- No main-wallet private key should be requested or used.
- Browser wallet connection may be used for user identity later, but it does
  not justify placing a private signing key in browser storage.

### Chain selection and safety checks

Before each write, the adapter should verify the numeric chain ID returned by
the EVM provider. The string Hub identifiers `mechain_400-1` and `me-chain`
must never be parsed or used as numeric EVM chain IDs.

At deployment and startup, also verify:

- Contract address is a valid EVM address.
- Runtime bytecode exists at the configured address.
- The configured ABI contains the expected function and event signatures.
- The connected EVM chain ID matches the configured expected value.
- Any environment label (e.g. Testnet) matches the configured endpoint and
  contract record.

An environment mismatch must block the write. Never construct an explorer URL
until its exact URL template has been confirmed.

## 3. Pending / confirmed / failed status model

### API-visible status values

Extend the current union from:

```text
offchain | mock | failed
```

to:

```text
offchain | mock | pending | confirmed | failed
```

The meanings are:

- `offchain`: no chain submission was attempted; this is not a failure.
- `mock`: local mock adapter returned a visibly mock receipt; never on-chain.
- `pending`: a real transaction hash exists, but chain confirmation/readback is
  not complete, or submission outcome is ambiguous and reconciliation is
  required.
- `confirmed`: a successful receipt was observed and the anchored record was
  read back and matched the expected audit ID and digest.
- `failed`: a definite terminal chain failure is known, such as a mined receipt
  with failure status or a definitive pre-broadcast validation/rejection.
  Preserve the actual error classification and any real transaction hash.
  A timeout by itself is not a definite failure.

A pending transaction with an unclear RPC outcome must stay pending until
reconciled. Do not report `failed` merely because an HTTP request timed out.

### State transitions

```text
offchain
  ├─ no live adapter / anchoring not requested ───────────────> offchain
  └─ persisted outbox item is ready to submit ────────────────> pending

pending
  ├─ transaction hash received ───────────────────────────────> pending
  ├─ receipt absent / RPC unavailable / uncertain broadcast ──> pending
  ├─ receipt failed or definite permanent error ──────────────> failed
  └─ successful receipt + matching on-chain readback ─────────> confirmed

failed
  ├─ explicit retry of a retryable failure ───────────────────> pending
  └─ no retry / permanent failure ────────────────────────────> failed

mock
  └─ mock-only verification; never transitions to confirmed
```

A successful receipt without a matching on-chain record is not `confirmed`.
Record it as pending/reconciliation-required or a definite verification
failure according to the observed evidence, and alert rather than silently
setting `confirmed`.

### Persistence and schemas

Update:

- `backend/app/db.py`: use a documented chain-status enum/constant and add
  fields such as `chain_error_code`, `chain_error_at`, `chain_attempt_count`,
  `chain_submitted_at`, `chain_confirmed_at`, `chain_block_number`,
  `chain_block_hash`, and `chain_contract_address`.
- `backend/app/database.py`: add an explicit migration/backfill path for new
  nullable columns and tables. Do not rely on `create_all()` to alter existing
  tables.
- `backend/app/schemas.py`: widen `AuditRead`, `TaskResponse`, and
  `VerifyResponse` status literals; add receipt/readback fields only when they
  contain real values.
- `backend/app/routes.py`: return persisted status and metadata without
  inventing a hash, confirmation, or explorer link.
- `backend/app/services/audit.py`: make status updates follow the state
  transitions above.
- `backend/app/services/executor.py`: make `is_mock` true only for `mock`; do
  not infer "live" from a non-mock status.
- `frontend/src/App.vue` and the eventual audit UI: display `Off-chain`,
  `MOCK`, `Pending`, `Confirmed`, or `Failed` explicitly. Show a transaction
  hash only if one was actually returned from the chain provider.

### UI mapping

| API status | UI label | Required behavior |
|---|---|---|
| `offchain` | `Off-chain` | Explain no chain write was attempted. |
| `mock` | `MOCK` | Explain local simulation only; never show a real explorer link. |
| `pending` | `Pending` | Show real hash if present, latest check time, and that confirmation/readback is incomplete. |
| `confirmed` | `On-chain · Confirmed` | Show actual hash, observed block/receipt metadata, and explorer URL only if its format is officially verified. |
| `failed` | `Failed` | Show safe error category and retryability; do not conceal whether a real transaction hash exists. |

## 4. On-chain readback and verification

### Verification criteria

Upgrade `AuditService.verify()` from local-only verification to a result with
independent scopes:

1. Recompute SHA-256 over the exact stored canonical report text.
2. Compare the recomputed digest to `AuditEvent.report_sha256`.
3. Query the configured chain and verify the EVM chain ID.
4. Query the configured contract for the audit ID, or use an explicitly
   documented and validated event lookup.
5. Compare the returned audit ID, agent ID, and output digest with the local
   record.
6. Verify the receipt: it succeeded, `receipt.transactionHash` equals the
   locally stored hash, and `receipt.to` equals the configured contract address.
7. For event-based readback, verify `log.address` equals the configured
   contract address and `topic0` equals `keccak256` of the event signature.
   Any contract can emit logs, so these address/topic checks are mandatory.
8. Report verified only if all required checks succeed.

Suggested response shape:

```json
{
  "audit_id": "...",
  "chain_status": "confirmed",
  "is_mock": false,
  "verification_scope": "offchain_digest_and_onchain_readback",
  "digest_match": true,
  "chain_record_found": true,
  "chain_record_match": true,
  "receipt_status": "success",
  "transaction_hash": "only-if-real",
  "block_number": 0,
  "stored_digest": "...",
  "recomputed_digest": "...",
  "onchain_digest": "...",
  "verified": true,
  "message": null
}
```

The sample values above describe field names only; they are not transaction
evidence. The implementation must not return fabricated values.

`verified` must be false when:

- The report is missing or its digest does not match.
- No chain record exists.
- RPC cannot be reached or the chain ID is wrong.
- The receipt failed or cannot be found.
- The on-chain digest or IDs differ from the expected values.
- The record is mock-only.
- The chain status is pending or failed.

If the chain is temporarily unavailable, return an explicit inconclusive/
unavailable message and preserve the persisted state. Do not turn a temporary
read failure into a claim that the record is absent or corrupted.

**Verification semantics change (mock vs on-chain).** The current implementation
reports `verified: true` when the local digest matches and a mock anchor label
is present. Under the live model, `verified` must mean **on-chain** verification
only. To avoid silently changing existing mock behavior, split the result into:

- `local_digest_verified` — the recomputed digest matches `report_sha256`
  (off-chain integrity), and
- `onchain_verified` — the on-chain record was read back and matched, with a
  successful receipt and address/topic checks.

The top-level `verified` field then means `onchain_verified` only. This is a
breaking change to the existing mock `verify` response and the demo script step
6; it must be applied as a deliberate migration with updated tests and demo.

### Events versus storage

For an audit record expected to be queried by ID, prefer a contract mapping plus
an event:

- `mapping(bytes32 => AuditRecord)` or an equivalent storage layout.
- `AuditRecord` stores only the audit ID, agent ID, output digest, and
  timestamp.
- An `AuditAnchored` event emits the same fields.
- Contract method `getAudit(bytes32 auditId)` returns the stored record.

Storage readback is preferable for deterministic current-state verification.
The event provides an immutable transaction-level receipt reference and useful
indexing data. The adapter may use the receipt's emitted event as an additional
check, but should not depend solely on an explorer's indexing service.

Do not rely only on `eth_getTransactionReceipt` for content verification: a
receipt proves transaction execution status and logs, not that the intended
record is still readable from the configured contract. Do not rely only on
local database values.

### Finality

The adapter should use a confirmation policy only after the network's EVM
receipt/finality guidance is confirmed. A successful receipt and matching
readback are the minimum evidence for `confirmed` in the MVP. If a
confirmation-depth requirement is configured, wait until it is met before
marking confirmed. Do not infer the EVM confirmation rule from general Hub or
CometBFT documentation.

### Local EVM verification (not ME Network evidence)

The full write path is exercised by `backend/tests/test_chain_anvil.py` against
a local `anvil` chain started with `--chain-id 400` and the real compiled
contract. These tests prove signing, broadcast, receipt handling, readback,
duplicate no-op, conflict rejection, wrong-chain refusal and end-to-end
access control. They are **local EVM** tests: they say nothing about ME Network
behaviour and must never be cited as chain integration evidence. The dev
private key is parsed from anvil's own startup output, never committed.

What only a real ME transaction can still settle: whether the network accepts
our `paris`-targeted bytecode, and the exact `eth_getTransactionReceipt` /
finality semantics on ME.

## 5. Retry and idempotency

### Stable identifiers

Use the persisted `AuditEvent.id` as the canonical audit ID. It already exists
before any chain write and remains stable through task replay.

The current unique index on `(agent_id, idempotency_key)` prevents duplicate
audit events from repeated task requests. It does not, by itself, prevent
duplicate chain transactions.

Define one deterministic contract key conversion, versioned and tested. For
example:

```text
auditKey = keccak256(UTF-8("QuantTrust/audit/v1:" + canonical_audit_uuid))
agentKey = keccak256(UTF-8("QuantTrust/agent/v1:" + canonical_agent_uuid))
```

The exact encoding is a contract/API decision and must be fixed in a spec and
test vectors before deployment. Do not alternate between UUID bytes,
lowercase/uppercase strings, and ad hoc hashes.

### Contract-side duplicate protection

The contract should reject conflicting duplicate IDs and make exact retries
safe:

- If an audit ID does not exist, store the digest and emit `AuditAnchored`.
- If it exists with the same agent ID and digest, treat the call as an
  idempotent no-op (or return a well-defined already-recorded result).
- If it exists with a different agent ID or digest, revert with a specific
  conflict error.
- Test both exact duplicate and conflicting duplicate cases.
- Restrict anchor writes to an authorized writer (`onlyWriter`). This is a hard
  requirement, consistent with `CONTRACTS.md` ("Only an authorized audit writer
  can anchor events"). Let the owner rotate the writer so a signing key can be
  replaced without redeploying. The event still must not contain reports or
  personal information.

A contract-level duplicate guard protects against double submissions even if
the application loses a response after broadcast or two workers race.

### Retry behavior

Retry must reuse the same audit ID and payload digest; it must not create a new
`AuditEvent` or rerun the agent task.

Before submitting a new transaction for a pending or failed audit:

1. Query the contract for the audit key.
2. If a record exists and matches the expected data, reconcile the local record
   to confirmed after validating the corresponding receipt evidence as
   required.
3. If a record exists but differs, stop and flag a conflict; never overwrite it.
4. If the previous transaction hash exists, query its receipt and transaction
   status before considering another submission.
5. If the prior outcome is uncertain, reconcile sender nonce and chain state
   before any new write; do not blindly rebroadcast.

For a definite retryable failure, enqueue another attempt using the same audit
key. Persist each real transaction hash and attempt outcome; never overwrite
the only record of an earlier transaction.

### Recovering a lost transaction hash

If the process died after broadcast but before persisting the hash, do not
resubmit blindly. Recover the hash with `eth_getLogs` filtered by contract
address, `AuditAnchored` topic0, and the deterministic audit key. If the hash
cannot be recovered, report `receipt_status: "unknown"` and a distinct
verification scope; never silently mark confirmed. This resolves the tension
between the recovery path and readback verification condition 6.

### Retry entry point

Add an owner-scoped endpoint, for example:

```text
POST /api/audit/{audit_id}/anchor/retry
```

It must:

- Verify that the audit belongs to the current owner.
- Reject denied events and events without a report/digest.
- Reject retry for `confirmed` or `mock` records.
- Return the existing pending status if a request is already in progress.
- Enqueue or mark the existing outbox item retryable; it must not create a
  second audit event.
- Require production owner authentication before the route is exposed beyond
  the local demo environment.

Automatic retries should be bounded, use exponential backoff with jitter, and
stop on permanent errors. Manual retry should remain available for recoverable
failures after the cause has been addressed.

## 6. Database commit versus chain write

### Current behavior and failure windows

`AuditService.create_success_event()` currently:

1. Adds the audit event and report.
2. Commits them to the database.
3. Calls the chain adapter.
4. Commits chain metadata/status separately.

This is necessarily non-atomic: SQLite and an external chain cannot participate
in one transaction.

Relevant scenarios:

| Scenario | Correct handling |
|---|---|
| DB commit succeeds, chain submit fails before broadcast | Keep report/audit; set or retain retryable status; preserve error category. Do not delete the audit. |
| DB commit succeeds, RPC times out during broadcast | Outcome is unknown. Keep pending/reconciliation-required; query chain before resubmitting. |
| Chain accepts transaction, process exits before DB stores hash | Outbox/audit survive; worker reconciles by contract audit key, known sender nonce, or provider lookup. Never assume no transaction was sent. |
| Receipt succeeds, readback does not match | Do not mark confirmed; raise reconciliation/verification failure and retain receipt evidence. |
| Chain confirms, DB update fails | The outbox remains recoverable; next worker pass re-reads contract/receipt and updates the DB. |
| DB commit fails before outbox is persisted | No write should be submitted. |

### Recommended MVP: transactional outbox

Create the audit, canonical report, and one outbox row in the same DB
transaction:

```text
AuditEvent(chain_status="pending")
Report(...)
ChainOutbox(audit_id UNIQUE, state="ready", attempt_count=0, next_attempt_at=...)
COMMIT
```

A worker processes ready rows and updates the outbox and audit status. The
database transaction makes the audit/report/outbox atomic locally; the worker
makes chain submission recoverable.

Suggested fields for `chain_outbox`:

- `id`
- `audit_id` (unique FK)
- `state`: `ready`, `leased`, `submitted`, `retry`, `done`, `terminal_failed`
- `attempt_count`
- `next_attempt_at`
- `lease_until`
- `last_error_code`
- `created_at`, `updated_at`

Track transaction attempts separately if preserving multiple transaction
hashes is required:

- `audit_id`
- `attempt_number`
- `tx_hash` (nullable until an actual hash is received)
- `nonce` (only if known and useful)
- `submitted_at`
- `receipt_status`
- `block_number`, `block_hash`
- `error_code`

A unique constraint on `(audit_id, attempt_number)` prevents duplicate attempt
rows. Store only real values.

### Worker options and MVP tradeoff

Recommended MVP worker:

- One in-process polling worker started with the FastAPI application lifespan.
- Poll `ready`/due `retry` rows, claim a row with a short lease, then perform
  bounded RPC operations.
- Keep the worker simple and dependency-free initially, but isolate it behind a
  worker/service module.
- Run a startup reconciliation scan for stale `leased` and `submitted` rows.
- Document that the first implementation supports one backend process/worker.
  SQLite and an in-process worker are not a multi-replica queue.

A FastAPI background task per request is simpler but is not durable: process
shutdown can lose execution. It may be used only as a wake-up optimization;
the database outbox must remain the source of truth.

If deployment later requires multiple backend replicas or robust scheduling,
move the outbox consumer to a separately operated worker or durable queue. That
is not required for the local MVP.

### MVP complexity assessment

- **Small but essential**: status fields, outbox row, one worker, bounded retry,
  status endpoint, deterministic tests.
- **Defer**: distributed queue, multi-worker leasing optimization, generic
  event-sourcing framework, mainnet support.
- Never simplify by marking the record confirmed at the time the RPC accepts a
  broadcast.

## 7. Idempotency and duplicate transaction protection

Use two independent layers:

1. **Application idempotency**
   - Preserve the existing unique `(agent_id, idempotency_key)` guard.
   - Replayed task requests return the existing audit/report.
   - Outbox has a unique `audit_id`, so one audit has one logical job.
   - A retry updates/reuses that job and does not create another audit.

2. **Contract idempotency**
   - Contract key is the deterministic hash of the stable audit UUID.
   - Exact duplicate anchor requests are safe and cannot create divergent
     records.
   - Conflicting data for the same key reverts.
   - This is required because RPC timeout after broadcast can leave the sender
     unsure whether a transaction reached the chain.

Do not rely solely on sender nonce for logical idempotency. Nonce prevents two
transactions from occupying the same sender sequence but does not prevent the
same audit from being included at a later nonce.

A per-signer submission lock may prevent local nonce races in a single process.
It is not a substitute for the contract duplicate guard and does not coordinate
multiple backend instances.

## 8. Timeouts, errors, and recovery

### RPC timeout

- Apply finite connect/read/write timeouts.
- Classify a timeout before any transaction bytes could have been sent
  separately from a timeout after broadcast may have occurred.
- If broadcast outcome is ambiguous, keep the audit `pending`, record an
  error code such as `submission_outcome_unknown`, and reconcile before retry.
- Never infer that a transaction was not broadcast solely from an HTTP timeout.
- Never discard a hash once a real hash has been observed.

### Pending too long

Use a configurable stale-pending threshold. It is an operational trigger for
reconciliation, not a chain fact or automatic failure threshold.

When exceeded:

1. Query receipt by known transaction hash.
2. Query contract state by audit key.
3. Check current chain ID and RPC health.
4. If available, inspect sender nonce and transaction lookup to resolve
   inclusion/absence.
5. Update to confirmed or failed only when evidence meets the transition rules.
6. Otherwise retain pending and expose an "awaiting reconciliation" explanation.

Do not publish an explorer link unless its exact pattern is confirmed.

### Gas insufficient

- Treat provider/receipt evidence as authoritative.
- Do not silently increase gas price or fee fields and resubmit.
- Record a safe error category and leave the outbox retryable only after the
  configured funding/fee issue is addressed.
- Do not expose private provider messages if they contain sensitive data.

### Nonce conflict

- Reconcile account pending/latest nonce and prior transaction receipts before
  retrying.
- Do not blindly increment nonce or replace a transaction.
- Persist actual nonce only if it was explicitly assigned/observed.
- Keep signer operations serialized in the single-worker MVP.
- If a transaction was replaced, preserve both real hashes and explain the
  replacement in the attempt history.

### Receipt revert

A mined receipt with failure status is a definite failed transaction. Persist
its real transaction hash, block information if returned, and a normalized
error category. Do not present the audit anchor as confirmed. Retry only after
the cause is fixed and only after checking whether the audit key already exists.

### RPC unavailable

Read failures do not imply absence of an on-chain record. Return an explicit
temporary verification-unavailable result and preserve the last known status.
Do not reset `confirmed` merely because a later read is unavailable; instead
show last verification time and current RPC availability separately.

### Testnet reset

Official sources state the testnet may reset periodically, which invalidates
deployed contract addresses and prior transactions. After a reset: preserve
historical attempt records; re-deploy the contract (a new address); re-anchor
using the same deterministic audit key; and have `verify` report when an anchor
resides on a contract that is no longer the configured current contract.

## 9. Proposed file changes

These are design targets, not changes made by this research.

| File | Proposed responsibility |
|---|---|
| `backend/app/chain/base.py` | Add submission and observation types; define transaction/readback methods; preserve `is_mock` boundary. |
| `backend/app/chain/mock.py` | Keep `MOCK-` receipts; adapt method signatures if the interface changes; never return live-style hashes or confirmation claims. |
| `backend/app/chain/me_network.py` | New EVM adapter; network validation, signing, broadcast, receipt and contract-state readback. Enable only after the ME Network integration gate passes. |
| `backend/app/chain/__init__.py` | Construct ME adapter only with complete valid settings; never silently fall back to mock. |
| `backend/app/config.py` | Add validated EVM endpoint, numeric chain ID, contract address, timeout, retry, confirmation and signer-source settings. Keep secrets redacted. |
| `backend/app/db.py` | Add audit chain metadata, outbox and optionally transaction-attempt model; add indexes/uniqueness constraints. |
| `backend/app/database.py` | Explicitly backfill/migrate new fields and tables for existing SQLite databases. |
| `backend/app/services/audit.py` | Persist audit/report/outbox atomically; implement safe status transitions and combined verification. |
| `backend/app/services/chain_worker.py` | New outbox consumer, polling, lease/recovery, bounded retries and reconciliation. |
| `backend/app/services/executor.py` | Preserve replay semantics; return `pending` after durable enqueue; keep `is_mock` specific to mock mode. |
| `backend/app/schemas.py` | Extend status literals and verification response fields; do not fabricate optional chain metadata. |
| `backend/app/routes.py` | Add owner-scoped retry endpoint and expose persisted status; require proper authentication before public deployment. |
| `frontend/src/App.vue` | Expand current `MOCK`/`DISABLED` badge to explicit chain modes and later show per-audit status. |
| `backend/tests/` | Test state machine, outbox recovery, idempotency, ambiguous broadcast, receipt failure, readback mismatch, and mock/live separation. |
| `contracts/` | Add an audit anchor contract and Foundry tests only after EVM and compiler compatibility are confirmed. |
| `docs/ME_NETWORK_NOTES.md` | Maintain official facts, unresolved items, source URLs, dates, and gate status. |
| `docs/CONTRACTS.md` | Finalize event/storage schema, duplicate behavior, access control, and test requirements before deployment. |

## 10. Tests required before enabling live writes

### Adapter tests with a fake provider

- Refuses a wrong numeric EVM chain ID.
- Refuses a missing contract address or missing contract bytecode.
- Does not expose key material in logs/errors/API.
- Stores `pending` only after a real provider response contains a transaction
  hash.
- Handles receipt-not-found as pending, not failed.
- Handles failed receipt as failed.
- Requires readback equality before confirmed.
- Handles RPC timeout after broadcast as unknown/pending and does not blindly
  resubmit.
- Does not return mock values from the ME adapter or live values from mock.

### Audit and outbox tests

- Audit, report, and outbox are committed together.
- Database failure before commit sends no transaction.
- Worker restart recovers ready/stale jobs.
- Duplicate task request reuses the same audit and outbox item.
- Retry does not create a second audit event.
- Concurrent retry is constrained by unique keys/worker lease.
- Confirmed status is never written on broadcast-only evidence.
- Verification returns false or unavailable on missing/mismatched chain data.
- Denial events have no anchor and cannot be retried as report anchors.

### Contract tests

- Authorized writer can anchor.
- Unauthorized writer cannot anchor.
- First anchor stores exact IDs/digest/timestamp and emits expected event.
- Exact duplicate is deterministic and idempotent.
- Same audit ID with different agent or digest reverts.
- No full report or personal data is stored or emitted.
- Audit ID conversion and digest encoding match backend test vectors.

### Target-network evidence

A local fake-provider test or a Mock adapter test is not evidence of ME Network
integration. After all gates pass, a separate explicitly authorized Testnet
exercise must record only actual returned transaction hashes, receipt data,
contract address, and independently inspected readback.

## 11. Mock/live boundary

- `MockChainAdapter` remains the default local development adapter until a
  deliberate configuration change.
- Mock receipts retain a visibly `MOCK-`-prefixed hash and
  `is_mock=True`.
- Mock verification scope remains local/mock and can never report an
  independently verified on-chain record.
- `me_network` mode must error at startup if configuration or the integration
  gate is incomplete. It must never silently use `MockChainAdapter`.
- Do not treat an off-chain DB commit as a chain transaction.
- Do not display transaction hashes, block numbers, addresses, signatures, or
  explorer links unless they were actually returned/observed.
- An on-chain digest establishes consistency with a known digest; it does not
  prove authorship, truth, originality, or correctness of the report.
- Full reports, prompts, personal data, and credentials remain off-chain.

## 12. Recommended implementation order

1. Obtain answers for the blocking Testnet parameters in
   `docs/ME_NETWORK_NOTES.md`.
2. Finalize the contract format and deterministic ID conversion; add local
   contract unit tests.
3. Expand status schemas and add database migration/backfill support.
4. Add transactional outbox and a recoverable single-process worker.
5. Expand the adapter boundary and preserve mock behavior.
6. Implement ME EVM adapter with strict chain/contract checks.
7. Add receipt and contract-state readback verification.
8. Add retry/reconciliation endpoint and UI status distinctions.
9. Run controlled Testnet integration only after explicit authorization and
   actual network confirmation.
10. Record actual deployment and transaction evidence only after independent
    inspection; do not make production claims from mock or unit-test evidence.
