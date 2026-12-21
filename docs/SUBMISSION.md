# HARBOR 2026 submission

Team `woodgatea` · Project QuantTrust · Track: AI & Trust Infrastructure
Deadline: **2026-12-21 15:59 UTC**

This file tracks the submission checklist from `ROADMAP.md` § Phase 5 so nothing
is claimed before it exists.

## Checklist

| Item | Status | Where |
|---|---|---|
| English README: problem, solution, architecture, setup, ME integration | **DONE (review before submit)** | `README.md` |
| Public repository or evaluator access to a private repository | **DONE (public)** | `https://github.com/kikiking9527/QuantTrust` (publicly accessible on GitHub) |
| Final commit hash recorded | **DONE** | `e8ac40de72b5bad428253ac71273a3be32b5ec8c` (pushed `main`) |
| Online demo or reproducible local run instructions | **DONE (local run)** | `README.md` § Local setup, `docs/DEMO_SCRIPT.md` |
| 3–5 minute English demo or English subtitles | **DONE (desktop narrated take; AI-generated cloned voice)** | `docs/media/quanttrust_demo_desktop.mp4` (3:00, real Safari + terminal session, English narration cloned from a team member's own recording with their consent, burned-in captions); storyboard `docs/DEMO_SCRIPT.md`; reference `docs/media/quanttrust_demo_reference.mp4` (2:57) |
| Actual ME Network contract/transaction/call evidence | **DONE** | `docs/ME_NETWORK_NOTES.md` § First real ME Network evidence |
| Team name `woodgatea` and captain's ME ID | **USER ACTION** | submission form |
| Every claim checked against working evidence | **ONGOING** | see "Claims and their evidence" |

## Final commit

Repository: `https://github.com/kikiking9527/QuantTrust`

`FINAL_COMMIT: e8ac40de72b5bad428253ac71273a3be32b5ec8c` (submitted code version; later metadata-only commits do not change it)

```sh
git rev-parse HEAD
```

## Claims and their evidence

| Claim | Evidence |
|---|---|
| Agent identity is server-bound; an agent cannot set or change its owner | `backend/app/services/identity.py`, `backend/tests/` (owner never read from request) |
| Authorization is deny-by-default and checked per scope | `backend/app/services/permissions.py`, permission tests incl. missing/expired/revoked/mismatched scope |
| A denied action is audited with no report and no chain commitment | `backend/app/services/executor.py`, `backend/tests/` |
| The report digest is reproducible | `POST /api/audit/{id}/verify` recomputes SHA-256 over canonical JSON |
| An audit digest is anchored on ME Network | tx `0xf5ec0e30bb5f564ba58a3fd259795920d5516822585b23a23a5a188bff6c32d7`, contract `0xeA9A5a50Ded88a110c0b12d6E6c8B161994c6E78` |
| The anchor is verifiable independently of the app | `cast call … getAudit(...)` returns the same digest (documented in `ME_NETWORK_NOTES.md`) |
| `confirmed` is never inferred from a transaction hash | `backend/app/chain/me_network.py` raises unless readback matches; `backend/tests/test_chain_anvil.py` |
| Mock is always labelled | `MOCK` badges and `MOCK-` prefixed refs; `backend/app/chain/mock.py` |
| Contract access control (writer-only, owner-rotatable writer, idempotent duplicates) | `contracts/test/QuantTrustAuditAnchor.t.sol`, 22 tests |
| Full test suite passes | `cd backend && uv run pytest -q` → 141 passed; `cd contracts && forge test` → 22 passed; `cd frontend && npm run build` → success |

## What is deliberately not claimed

- No mainnet deployment, no production use, no audited contract.
- No explorer links: the ME testnet explorer transaction URL template is
  unconfirmed, so the product renders none rather than a guessed one.
- A digest proves integrity against a known digest; it does not prove the
  report is true, the agent did the work, or the timestamp is honest.
- ME ID binding is not claimed as required or as done (the official reply only
  describes SDK read methods).

## User actions before submitting

1. Upload the English project summary PDF and `docs/media/quanttrust_demo_desktop.mp4` (3:00 narrated desktop demo) to the HARBOR 2026 submission portal.
2. Fill in team name `woodgatea` and the captain's ME ID from registration in the submission form and PDF.
3. Verify the submission status in the HARBOR portal before the deadline (**2026-12-21 23:59 UTC+8** / `15:59 UTC`).
