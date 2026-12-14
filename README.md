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
Phase 1 (repository skeleton) is implemented: Vue 3 + TypeScript frontend, FastAPI backend with a `/health` endpoint, SQLite persistence, and a chain adapter interface with an explicitly labeled `MOCK` implementation. Business features (agent identity, permission policy, audit, demo agent) are not implemented yet. Do not describe any chain integration as live until a real ME Network transaction has been confirmed and independently inspected.

## Repository structure
- `frontend/` — Vue dashboard
- `backend/` — FastAPI services and permission enforcement
- `agent/` — demo agent (planned)
- `contracts/` — Solidity contracts and tests (planned)
- `docs/` — network notes, demo, and deployment documentation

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

The Vite dev server proxies `/api` and `/health` to the backend, so the frontend calls the backend same-origin by default. Leave `VITE_API_BASE` empty to use the proxy. Direct cross-origin calls are not supported yet (no CORS configured).

The chain adapter defaults to an explicitly labeled `MOCK` implementation. Live ME Network writes stay disabled until the network parameters in `docs/ME_NETWORK_NOTES.md` are verified.

## Security
Never commit private keys, seed phrases, access tokens, or `.env` files. Use a dedicated test wallet. Full prompts and reports remain off-chain.

## Limitations
A blockchain hash can demonstrate that later content matches a previously anchored digest. It does not prove that an AI output is true, correct, authored by a claimed person, or legally owned by that person.
