# QuantTrust — Architecture

## 1. High-level design

```text
Vue 3 Dashboard
      |
      v
FastAPI Backend  <------> SQLite (MVP metadata and report references)
      |
      +---- Identity Service
      |
      +---- Permission Policy Engine ----> deny-by-default checks
      |
      +---- Agent Executor ----> Demo Research Agent
      |
      +---- Audit Service ----> canonical JSON + SHA-256
      |                              |
      |                              v
      +------------------------> ME Network Adapter
                                     |
                                     v
                              Solidity contracts
```

## 2. Trust boundaries
- Browser: untrusted client. It may request actions but cannot make authorization decisions.
- API: policy enforcement point. Every protected operation is checked here.
- Agent runtime: treated as untrusted with respect to permissions. It cannot bypass API checks.
- Database: stores operational metadata and off-chain report content.
- ME Network: stores verifiable registration/permission/audit commitments according to the final contract design.

## 3. Core services
### IdentityService
- Create and retrieve agent records.
- Enforce owner-only update/disable operations.
- Mirror confirmed chain identifiers and transaction references.

### PermissionService
- Grant/revoke permission records.
- Evaluate `(owner, agent_id, action, resource, current_time)`.
- Return structured allow/deny decision and reason.
- Never trust permission claims supplied by the agent itself.

### AgentExecutor
- Receives a task request.
- Calls PermissionService before any protected work.
- Executes deterministic demo logic.
- Returns output plus structured execution metadata.

### AuditService
- Canonicalizes JSON using a documented deterministic serialization.
- Computes SHA-256 over exact canonical bytes.
- Stores the exact canonical JSON off-chain (in a local `reports` table).
- Calls chain adapter to anchor digest and minimal metadata (mock only until ME Network parameters are verified).
- Provides a verification method that recomputes the digest from the stored canonical text and compares it with the recorded digest. This is a **local off-chain + mock** verification, not an independent chain read; it does not prove truth, authorship, or on-chain integrity.

### ChainAdapter
- Abstract interface for chain reads/writes.
- Has `mock` and `me_network` implementations.
- `mock` is for local development only and must be visibly labeled.
- `me_network` must not be enabled until RPC, chain ID, contract deployment process, and explorer details are verified from official documentation.

## 4. Suggested API
- `POST /api/agents` — register agent.
- `GET /api/agents` — list agents for current demo owner.
- `GET /api/agents/{agent_id}` — retrieve agent.
- `POST /api/agents/{agent_id}/disable` — disable agent.
- `POST /api/agents/{agent_id}/permissions` — grant permission.
- `GET /api/agents/{agent_id}/permissions` — list permissions.
- `DELETE /api/permissions/{permission_id}` — revoke permission.
- `POST /api/agents/{agent_id}/tasks` — execute protected demo task.
- `GET /api/audit/{audit_id}` — retrieve audit record.
- `POST /api/audit/{audit_id}/verify` — verify report digest and chain anchor.

All mutating endpoints must authenticate/identify the acting owner in the MVP. If full wallet signature authentication is not yet integrated, use a clearly labeled local demo owner and do not claim production-grade authentication.

## 5. Data model (MVP)
### Agent
- `id` (UUID)
- `chain_agent_id` (nullable until registered on-chain)
- `owner_id`
- `name`
- `description`
- `version`
- `capabilities_json`
- `status`
- `created_at`
- `chain_tx_hash` (nullable)

### Permission
- `id` (UUID)
- `agent_id`
- `owner_id`
- `action`
- `resource`
- `expires_at` (nullable)
- `revoked_at` (nullable)
- `chain_permission_ref` (nullable)
- `chain_tx_hash` (nullable)

### AuditEvent
- `id` (UUID)
- `agent_id`
- `permission_id` (nullable)
- `action`
- `resource`
- `outcome`
- `reason` (nullable)
- `report_storage_ref` (nullable)
- `report_sha256`
- `created_at`
- `chain_tx_hash` (nullable)
- `chain_event_ref` (nullable)
- `chain_status`
- `idempotency_key` (nullable; unique per `(agent_id, idempotency_key)` when present)
- `authorization_json` (nullable; the per-scope authorization decisions)

### Report
- `id` (UUID)
- `audit_id` (unique FK to `audit_events.id`)
- `canonical_json` (the exact canonical JSON text, off-chain)
- `created_at`

## 6. Security and privacy
- Use environment variables for secrets; commit `.env.example`, never `.env`.
- Do not store private keys in the backend database.
- Prefer wallet signing or a test-only deployer key held outside the repository for demo transactions.
- Rate-limit public write endpoints if exposed.
- Validate all IDs and scopes.
- Keep full report content off-chain.
- Do not log prompts, credentials, or sensitive user data.
- Use UTC and deterministic JSON canonicalization.
- On-chain data is public and generally permanent; only publish non-sensitive commitments.

## 7. Reliability
- Chain writes are asynchronous from the UI perspective: show `Pending`, then `Confirmed` or `Failed`.
- Do not mark an audit event `Confirmed` until receipt status is successful.
- Persist transaction hash only after the transaction is broadcast.
- Provide retry handling without creating duplicate audit entries; use a unique audit ID/idempotency key.
