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
The end-to-end core workflow is implemented: Vue 3 + TypeScript frontend, a FastAPI backend with SQLite persistence, agent identity registration and listing, scoped permission grant/list/revoke, a server-side deny-by-default authorization policy, a deterministic demo research agent, protected task execution, and audit events with a canonical SHA-256 digest anchored to ME Network. The backend is authoritative — owners are bound on the server (not accepted from clients) and every authorization decision returns an explicit allow/deny with a reason. Anchoring is real on the ME testnet (see below); in the default local configuration the adapter is `MOCK` and every record says so.

The Phase 4 dashboard is in place: an Overview landing page (interactive trust-lifecycle preview, architecture summary, and recorded ME Testnet evidence) that transitions into the Live Console (`#console`) with agent registration and selection, permission table with grant/revoke, protected-task runner with idempotent replay, an audit timeline with digest and chain status, and a verification panel. Every record is labelled `MOCK`, `OFF-CHAIN`, `CONFIRMED` or `FAILED` according to what actually exists, and no explorer link is rendered because the ME testnet explorer URL template is still unverified.

The ME write path is implemented for audit anchors only (identity and permission state stay off-chain): it validates the numeric EVM chain ID, signs and broadcasts only when `QT_ALLOW_LIVE_CHAIN_WRITE` is enabled with a contract address and testnet signer, and marks a record `confirmed` only after a mined receipt **and** an on-chain readback matching the payload. `verify` reports the on-chain readback separately from the local digest check. The full lifecycle is tested against a local anvil EVM in `backend/tests/test_chain_anvil.py`; that is local evidence, not ME Network evidence.

An audit-anchor contract is deployed on the ME **testnet** at `0xeA9A5a50Ded88a110c0b12d6E6c8B161994c6E78`, and one audit digest has been anchored and independently read back (`docs/ME_NETWORK_NOTES.md` records the transaction hashes and block numbers). The testnet may reset, so the address is ephemeral; nothing is deployed on mainnet. Do not describe any chain integration as live beyond these recorded testnet transactions.

## API endpoints
- `POST /api/agents`, `GET /api/agents`, `GET /api/agents/{id}`, `POST /api/agents/{id}/disable`
- `POST /api/agents/{id}/permissions`, `GET /api/agents/{id}/permissions`, `DELETE /api/permissions/{id}`
- `POST /api/agents/{id}/tasks` (protected execution; idempotent via `idempotency_key`)
- `GET /api/agents/{id}/audit` (newest-first timeline, metadata only), `GET /api/audit/{id}`, `POST /api/audit/{id}/verify`

## Repository structure
- `frontend/` — Vue dashboard (`src/api.ts` typed client, `src/components/` panels)
- `backend/` — FastAPI services, permission enforcement, and the in-process deterministic demo agent (`app/demo_agent.py`)
- `agent/` — separate agent runtime (planned; the LLM-backed agent behind an interface)
- `contracts/` — audit-anchor Solidity contract (deployed on ME testnet) and Foundry tests
- `docs/` — ME network notes, chain design, demo script, and submission checklist

## Local setup
Backend (Python 3.11+, using `uv`):
```sh
cd backend
cp .env.example .env
uv sync --all-groups
uv run uvicorn app.main:app --reload   # http://localhost:8000/health
uv run pytest -q
```

Without `uv` (standard `venv` + `pip`, e.g. Windows PowerShell):
```powershell
cd backend
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\pip install fastapi "uvicorn>=0.30" "pydantic>=2.7" "pydantic-settings>=2.3" "sqlalchemy>=2.0" "web3>=8.0,<9" "pytest>=8.0" "httpx>=0.27"
.\.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000
.\.venv\Scripts\pytest -q
```

Frontend (Node 20+):
```sh
cd frontend
cp .env.example .env.local
npm install
npm run dev                          # http://localhost:5173
```

The Vite dev server proxies `/api` and `/health` to the backend, so the frontend calls the backend same-origin by default. Leave `VITE_API_BASE` empty to use the proxy. If the backend is not on port 8000, set `VITE_PROXY_TARGET` when starting the dev server (macOS/Linux: `VITE_PROXY_TARGET=http://127.0.0.1:8010 npm run dev`; Windows PowerShell: `$env:VITE_PROXY_TARGET="http://127.0.0.1:8010"; npm run dev`). Direct cross-origin calls are not supported yet (no CORS configured).

The chain adapter defaults to an explicitly labeled `MOCK` implementation. A live adapter validates the numeric EVM chain ID before signing, and live writes stay denied unless explicitly enabled (see below).

## ME Network integration
Confirmed testnet parameters (recorded with sources in `docs/ME_NETWORK_NOTES.md`):

| Parameter | Value |
|---|---|
| EVM JSON-RPC | `https://beta-hub-8545.explorer-testnet.me` |
| EVM chain ID | `400` (`0x190`); `mechain_400-1` is the Cosmos chain ID |
| Gas token | `umec`; `1 MEC = 10^8 umec = 10^18 wei` |

Real testnet evidence (not a mock):

| Item | Value |
|---|---|
| Audit-anchor contract | `0xeA9A5a50Ded88a110c0b12d6E6c8B161994c6E78` |
| Deployment tx / block | `0x09435aa045c571629b992860db1a4696c3358f8c707aa7eb1da031940639dc7f` / `5860977` |
| Anchored audit tx / block | `0xf5ec0e30bb5f564ba58a3fd259795920d5516822585b23a23a5a188bff6c32d7` / `5860990` |

The anchor was independently read back with `cast call … getAudit(bytes32)`,
which returned the same digest the backend stored. Testnet may reset, so the
contract address is ephemeral.

Live writes are **denied by default**. Enabling them requires
`QT_ALLOW_LIVE_CHAIN_WRITE=true`, a contract address and a dedicated testnet
signer; see `backend/.env.example`.

## Documentation
- `docs/DEMO_SCRIPT.md` — 3–5 minute demo narration and exact UI steps.
- `docs/SUBMISSION.md` — submission checklist and claim-to-evidence table.
- `docs/ME_NETWORK_NOTES.md` — confirmed ME parameters, evidence, open items.
- `docs/CHAIN_INTEGRATION.md` — chain workflow design (status model, readback).
- `docs/ME_TEAM_QUESTIONS.md` — what was asked of the ME team and what was answered.

## Demo environment
`scripts/demo_setup.sh` resets the demo database, starts the backend and the Vite
dev server, and waits (Ctrl-C stops both):

```sh
scripts/demo_setup.sh                     # live ME testnet chain
QT_DEMO_CHAIN=mock scripts/demo_setup.sh   # fully local, no chain needed
```

It reads the testnet signer from `backend/.env.testwallet`, refuses an RPC whose
EVM chain ID is not `400`, and prints the URL to open.

## Security
Never commit private keys, seed phrases, access tokens, or `.env` files. Use a dedicated test wallet. Full prompts and reports remain off-chain.

## Limitations
A blockchain hash can demonstrate that later content matches a previously anchored digest. It does not prove that an AI output is true, correct, authored by a claimed person, or legally owned by that person.
