# QuantTrust

**Verifiable identity, scoped permissions, and tamper-evident audit trails for AI agents.**

Team: `woodgatea`  
Event: MetaEarth HARBOR 2026  
Primary track: AI & Trust Infrastructure

## What it does
QuantTrust gives an AI agent a registered identity, requires explicit scoped authorization before protected actions, and anchors a digest of important outputs on ME Network for later integrity verification.

## MVP workflow
1. Register an agent.
2. Grant scoped permission.
3. Execute a protected demo task.
4. Hash the output and create an audit record.
5. Verify the output digest against the audit commitment.
6. Revoke permission and confirm that execution is denied.

## Status
The end-to-end core workflow is implemented end to end (off-chain, with an explicitly labelled `MOCK` chain anchor): Vue 3 + TypeScript frontend, a FastAPI backend with SQLite persistence, agent identity registration and listing, scoped permission grant/list/revoke, a server-side deny-by-default authorization policy, a deterministic demo research agent, protected task execution, and audit events with a canonical SHA-256 digest plus a mock anchor. The backend is authoritative — owners are bound on the server (not accepted from clients), every authorization decision returns an explicit allow/deny with a reason, and no live chain write is performed.

The Phase 4 dashboard is in place: agent registration and selection, permission table with grant/revoke, protected-task runner with idempotent replay, an audit timeline with digest and chain status, and a verification panel. Every record is labelled `MOCK`, `OFF-CHAIN`, `CONFIRMED` or `FAILED` according to what actually exists, and no explorer link is rendered because the ME testnet explorer URL template is still unverified.

The ME write path is implemented for audit anchors only (identity and permission state stay off-chain): it validates the numeric EVM chain ID, signs and broadcasts only when `QT_ALLOW_LIVE_CHAIN_WRITE` is enabled with a contract address and testnet signer, and marks a record `confirmed` only after a mined receipt **and** an on-chain readback matching the payload. `verify` reports the on-chain readback separately from the local digest check. The full lifecycle is tested against a local anvil EVM in `backend/tests/test_chain_anvil.py`; that is local evidence, not ME Network evidence.

An audit-anchor contract exists in `contracts/` with Foundry tests, but it has **not** been deployed. Connection parameters for the ME testnet are confirmed (EVM RPC `https://beta-hub-8545.explorer-testnet.me`, chain ID `400`, `1 MEC = 10^18 wei`) and recorded with evidence in `docs/ME_NETWORK_NOTES.md`; what remains is test MEC in the dedicated test wallet, plus closing three technical facts with our first real transaction. Do not describe any chain integration as live until a real ME Network transaction has been confirmed by on-chain readback and is independently inspectable.

## API endpoints
- `POST /api/agents`, `GET /api/agents`, `GET /api/agents/{id}`, `POST /api/agents/{id}/disable`
- `POST /api/agents/{id}/permissions`, `GET /api/agents/{id}/permissions`, `DELETE /api/permissions/{id}`
- `POST /api/agents/{id}/tasks` (protected execution; idempotent via `idempotency_key`)
- `GET /api/agents/{id}/audit` (newest-first timeline, metadata only), `GET /api/audit/{id}`, `POST /api/audit/{id}/verify`

## Repository structure
- `frontend/` — Vue dashboard (`src/api.ts` typed client, `src/components/` panels)
- `backend/` — FastAPI services, permission enforcement, and the in-process deterministic demo agent (`app/demo_agent.py`)
- `agent/` — separate agent runtime (planned; the LLM-backed agent behind an interface)
- `contracts/` — audit-anchor Solidity contract and Foundry tests (not deployed)
- `docs/` — network notes, chain integration design, and the pending ME team questions

## Local setup
Backend (Python 3.11+, uses `uv`):
```sh
cd backend
cp .env.example .env
uv sync --all-groups
uv run uvicorn app.main:app --reload   # http://localhost:8000/health
uv run pytest -q
```

Frontend (Node 20+):
```sh
cd frontend
cp .env.example .env.local
npm install
npm run dev                          # http://localhost:5173
```

The Vite dev server proxies `/api` and `/health` to the backend, so the frontend calls the backend same-origin by default. Leave `VITE_API_BASE` empty to use the proxy. If the backend is not on port 8000, set `VITE_PROXY_TARGET` when starting the dev server (e.g. `VITE_PROXY_TARGET=http://127.0.0.1:8010 npm run dev`). Direct cross-origin calls are not supported yet (no CORS configured).

The chain adapter defaults to an explicitly labeled `MOCK` implementation. Live ME Network writes stay disabled until the network parameters in `docs/ME_NETWORK_NOTES.md` are verified.

## Security
Never commit private keys, seed phrases, access tokens, or `.env` files. Use a dedicated test wallet. Full prompts and reports remain off-chain.

## Limitations
A blockchain hash can demonstrate that later content matches a previously anchored digest. It does not prove that an AI output is true, correct, authored by a claimed person, or legally owned by that person.
