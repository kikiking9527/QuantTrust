# QuantTrust — AI Coding Instructions

## Project identity
- Project: QuantTrust
- Team: woodgatea
- Event: MetaEarth HARBOR 2026
- Primary track: AI & Trust Infrastructure
- Product: verifiable identity, explicit authorization, and tamper-evident audit trails for AI agents.
- UI direction: Web3 developer platform — dark, precise, technical, data-dense but readable.

## Mission
Build a small, working product whose core workflow genuinely interacts with ME Network:
1. Register an AI agent identity.
2. Let an authorized owner grant and revoke scoped permissions.
3. Require backend authorization checks before protected agent actions.
4. Record an audit event and a content hash on ME Network.
5. Verify the on-chain record and report integrity.

Do not expand scope until this workflow works end to end.

## Required engineering rules
- Never fake blockchain integration. Never fabricate transaction hashes, block numbers, contract addresses, signatures, or explorer links.
- Never label a local database write as an on-chain transaction.
- Keep chain-specific values in environment configuration. Do not guess RPC URLs, chain IDs, explorer URLs, token addresses, or ME ID integration details.
- Before implementing chain integration, verify current ME Network documentation and record confirmed values in `docs/ME_NETWORK_NOTES.md`, with source links and date checked.
- If a required ME Network detail is unknown, stop and report the exact missing detail. Use a local mock adapter only for UI development, clearly marked `MOCK`; never present it as a live chain.
- Do not put private keys, seed phrases, API keys, or user secrets in source control, logs, browser storage, or screenshots.
- Use a dedicated test wallet and test network where available. Never request or use the user's main wallet private key.
- Backend authorization is authoritative. Hiding UI controls is not authorization.
- Deny by default. Check agent status, owner, scope, expiry, revocation, and resource/action match on every protected operation.
- An agent cannot grant itself permissions or alter its own owner.
- Keep personal data and full reports off-chain. Store only minimal metadata and cryptographic hashes on-chain.
- A hash proves integrity against a known digest; it does not prove authorship, truth, originality, or copyright ownership.
- Use UTC timestamps and deterministic canonicalization before hashing JSON.
- Validate all external input. Use typed models and explicit error responses.
- Add tests for every permission decision and contract access-control rule.
- Keep changes small. Do not silently rewrite unrelated files.
- Do not add dependencies without explaining why.
- No production claims until the flow has been tested on the target ME Network and the transaction can be independently inspected.

## Preferred stack
- Frontend: Vue 3 + TypeScript + Vite.
- Backend: Python + FastAPI + Pydantic.
- Database: SQLite for the first local MVP; PostgreSQL only if required by deployment.
- Contracts: Solidity + Foundry, subject to ME Network EVM compatibility confirmation.
- Chain adapter: use the simplest supported EVM library after confirming network compatibility.
- Agent: a deterministic demo agent first; add an LLM provider behind an interface.
- Tests: pytest; Foundry tests for contracts; frontend component tests only where useful.
- Deployment: Docker only if it materially simplifies the demo.

## Architecture boundaries
- `frontend/`: presentation and wallet connection; no secret keys.
- `backend/`: API, identity/permission policy enforcement, audit orchestration.
- `agent/`: demo agent and task execution; must call backend authorization before protected actions.
- `contracts/`: on-chain registry, permission state, and audit anchoring.
- `docs/`: decisions, confirmed network parameters, demo and submission evidence.

## Development workflow
1. Read `PRD.md`, `ARCHITECTURE.md`, `CONTRACTS.md`, and `ROADMAP.md`.
2. Inspect the existing repository before changing it.
3. Implement one roadmap task at a time.
4. Add/update tests.
5. Run tests and report exact commands/results.
6. Summarize changed files, assumptions, blockers, and next task.

## Definition of done
A feature is done only when:
- implementation exists;
- relevant tests pass;
- failure cases are handled;
- docs are updated;
- chain-dependent features have real target-network evidence, not mock evidence.

## UI design
- Dark developer-console visual language.
- Clear hierarchy, restrained accent color, readable contrast.
- Prioritize identity status, permission state, audit events, transaction status.
- Show explicit labels: `On-chain`, `Off-chain`, `Pending`, `Failed`, `Mock`.
- Never use decorative fake charts or fabricated activity.
