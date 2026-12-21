# QuantTrust — Hackathon Roadmap

## Delivery principle
Deadline-driven solo build. Prioritize one end-to-end workflow over feature breadth. Do not add P1/P2 features until P0 acceptance criteria are met.

## Phase 0 — Verify event/network requirements
- [x] Confirm team registration and submission portal status for team `woodgatea`. (confirmed by team lead, 2026-12-14)
- [ ] Confirm exact ME Network documentation and network parameters. (partially: RPC/chain ID/Ethermint/account model confirmed; open items in `docs/ME_NETWORK_NOTES.md`, questions drafted in `docs/ME_TEAM_QUESTIONS.md`)
- [x] Confirm ME ID advanced verification status for every listed team member. (confirmed by team lead, 2026-12-14)
- [ ] Confirm permitted test environment and test token process. (no self-service faucet found; request drafted in `docs/ME_TEAM_QUESTIONS.md`)
- [ ] Create `docs/ME_NETWORK_NOTES.md` with source URLs and date checked. (file exists; chain parameters still TBD)

## Phase 1 — Repository and skeleton
- [x] Initialize Vue 3 + TypeScript frontend.
- [x] Initialize FastAPI backend.
- [x] Add SQLite persistence for MVP.
- [x] Add `/health` endpoint.
- [x] Add `.env.example` and `.gitignore`.
- [x] Add API and project run instructions.
- [x] Add a chain adapter interface with an explicitly labeled mock implementation.

## Phase 2 — Core product
- [x] Agent registration and listing.
- [x] Permission grant/list/revoke.
- [x] Backend deny-by-default authorization policy.
- [x] Deterministic demo research agent.
- [x] Successful authorized task execution.
- [x] Denied task after permission revocation.
- [x] Audit event and canonical output digest. (off-chain + MOCK anchor; real on-chain anchoring is Phase 3)

## Phase 3 — ME Network integration
- [x] Implement the audit-anchor contract. (`contracts/src/QuantTrustAuditAnchor.sol`; identity/permission state stays off-chain per `ARCHITECTURE.md`)
- [x] Add Foundry tests. (22 passed; `contracts/test/QuantTrustAuditAnchor.t.sol`)
- [x] Confirm ME Network testnet connection parameters. (`https://beta-hub-8545.explorer-testnet.me`, EVM chain ID `400`, `1 MEC = 10^18 wei`; official team reply + live probe, recorded in `docs/ME_NETWORK_NOTES.md`)
- [x] Implement the live audit-anchor write path with receipt + readback verification. (audit anchors only; gated by `QT_ALLOW_LIVE_CHAIN_WRITE`; verified end to end on a local anvil EVM, not yet on ME Network)
- [x] Claim test MEC into the dedicated test wallet. (2 MEC from the Hub faucet, 2026-12-15)
- [x] Deploy to the appropriate network. (`0xeA9A5a50Ded88a110c0b12d6E6c8B161994c6E78` on the ME testnet; testnet may reset)
- [x] Record actual contract address and deployment transaction. (tx `0x09435aa045c571629b992860db1a4696c3358f8c707aa7eb1da031940639dc7f`, block 5860977; in `docs/ME_NETWORK_NOTES.md`)
- [x] Anchor an audit digest. (audit `5d35e011-…`, tx `0xf5ec0e30bb5f564ba58a3fd259795920d5516822585b23a23a5a188bff6c32d7`)
- [x] Verify transaction receipt and read back the record/event. (receipt status 1; `getAudit` returned the stored digest and agent key)
- [ ] Add explorer links based only on verified explorer URL. (URL template still unconfirmed, so the dashboard renders none)

## Phase 4 — Dashboard and demo polish
- [x] Dark Web3 developer-console dashboard.
- [x] Agent identity details and status.
- [x] Permission table with grant/revoke actions.
- [x] Task execution panel.
- [x] Audit timeline with digest and chain status.
- [x] Verification result page. (verification panel inside the audit timeline; explicitly labelled local/mock)
- [x] Responsive layout and clear empty/error/loading states.

## Phase 5 — Submission
- [x] English README with problem, solution, architecture, setup, and ME integration.
- [x] Public repository or evaluator access to private repository. (public at `https://github.com/kikiking9527/QuantTrust`)
- [x] Final commit hash recorded. (`d346a15`, `docs/SUBMISSION.md`)
- [x] Online demo or reproducible local run instructions. (local run instructions in `README.md`; no hosted demo)
- [x] 3–5 minute English demo or English subtitles. (`docs/media/quanttrust_demo_harbor_1080p.mp4`, 4:09 1080p narrated live demo + sidecar `.srt`; earlier 3:00 take `docs/media/quanttrust_demo_desktop.mp4`; storyboard `docs/DEMO_SCRIPT.md`)
- [x] Actual ME Network contract/transaction/call evidence. (deploy `0x09435a…dc7f`, anchor `0xf5ec0e…32d7`; `docs/ME_NETWORK_NOTES.md`)
- [ ] Final submission uses team name `woodgatea` and team captain's ME ID. (user action: submission form)
- [x] Check every claim against working evidence. (claim-to-evidence table in `docs/SUBMISSION.md`)

## Demo script (target 3–5 minutes)
1. Show QuantTrust dashboard and explain the trust problem.
2. Register a research agent and show its identity.
3. Grant scoped permission for `market:read` and `report:create` on `QQQ`.
4. Execute the demo task and show the report.
5. Show the report digest and confirmed ME Network transaction.
6. Open verification and show digest match.
7. Revoke permission and rerun; show backend denial.
8. Close with architecture and current limitations.

## Scope cut line
If time becomes critical:
- Keep one agent, one owner, two permissions, one task, one audit event.
- Keep one compact contract if possible.
- Remove LLM integration before removing real ME Network interaction.
- Remove visual polish before weakening authorization tests.
- Never replace a required real chain interaction with a fake transaction.
