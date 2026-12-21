# Demo script (3–5 minutes)

English narration script for the HARBOR 2026 submission video. Target runtime
**≈4:10**. Exact UI actions are included so the recording can be done without
improvisation.

## Reference recording

`docs/media/quanttrust_demo_reference.mp4` (2:57, narrated, English captions
burned in) with a sidecar `docs/media/quanttrust_demo_reference.srt`.

It walks the real dashboard against the ME testnet: frames captured from the
app page itself at each step, stitched into video, with narration synthesized
locally (macOS `say`, voice Samantha) and captions generated from the narration
timing. Because no desktop capture is involved, it is not affected by
multi-monitor or Spaces layout.

It is **not** the final video: the voice is synthetic, not a human presenter.
Use it as a storyboard, subtitle source and pacing reference, then record the
final take with your own voice if you want one.

`docs/media/quanttrust_demo_desktop.mp4` (3:00) is the narrated desktop
walkthrough: a real Safari + terminal session against the ME testnet, extended
at each step so the narration and captions line up with it. The narration is
not a human presenter: it is a locally generated AI voice cloned from a team
member's own recorded sample, with that speaker's consent (Chatterbox TTS,
generated on the team's machine). The desktop capture is the evidence, the
narration is the explanation.

How it was produced:

```sh
scripts/demo_setup.sh                     # fresh environment, live chain
# 9 app-page frames captured through the in-app browser at each demo step
say -v Samantha -r 160 -o seg.wav "<narration>"   # per segment
ffmpeg ... -loop 1 -i frame.jpg -i seg.wav ...     # one clip per segment
ffmpeg -f concat -i list.txt -c copy final.mp4     # concatenate
```

Before recording, read "Setup for recording" and "What not to claim" below.

---

## 0:00–0:25 · Problem (no clicks)

> "When an AI agent acts on your behalf, three questions matter: Who is this
> agent? Was this specific action authorized? And can anyone prove afterwards
> that the output was not altered?
>
> QuantTrust answers all three. An agent gets a registered identity, the owner
> grants narrow permissions, every protected action is checked server-side, and
> a digest of the result is anchored on ME Network so a third party can verify
> it later."

Show the dashboard at `http://127.0.0.1:5173/`.

## 0:25–0:45 · Architecture in one breath

Point at the status bar and the card layout.

> "Vue dashboard, FastAPI backend with SQLite, and an audit-anchor contract on
> ME Network. Identity and permission state stay off-chain; only a 32-byte
> digest and minimal metadata go on-chain. The status bar shows the chain mode
> honestly: `MOCK` locally, `LIVE` when a real ME RPC is configured, and
> `ANCHOR WRITE` separately, because being connected is not the same as being
> allowed to write."

## 0:45–1:15 · Register the agent

Click **Register agent** (fields are pre-filled: `Demo Research Agent`,
`0.1.0`, capabilities `market:read, report:create`).

> "Registering creates the agent identity. The owner is bound by the server,
> never taken from the request, so an agent cannot claim someone else as owner.
> The list below shows status and identity."

## 1:15–1:45 · Grant scoped permissions

In **Scoped permissions**, action `market:read`, resource `QQQ`, click
**Grant permission**. Then switch the action to `report:create` and grant again.

> "Permissions are explicit and narrow: an action, a resource, and optionally an
> expiry. Nothing is implied. The task needs both `market:read` and
> `report:create` on `QQQ`, and the backend checks each one independently."

## 1:45–2:30 · Execute the protected task

In **Protected task**, click **Execute task**.

> "The agent asks the backend to run a market snapshot analysis. Before the
> agent runs, the backend authorizes every required scope. Here both are
> granted, so it runs and returns a report."

Point at the result block: HTTP 201, report JSON, digest.

> "The report is canonicalized, hashed with SHA-256, stored off-chain, and the
> digest is what gets committed on-chain."

Click **Execute task** once more without changing anything.

> "Re-sending the same idempotency key replays the stored result, HTTP 200,
> with no second execution and no second anchor. That is why the key is
> explicit and resettable."

## 2:30–3:20 · The ME Network anchor

In the **Audit trail**, point at the newest ALLOWED event and its badge.

> "This event is `CONFIRMED`, not `MOCK`: a real transaction was mined on ME
> testnet and then read back from the contract."

Click **Inspect** on that event. Point at the chain reference.

> "The transaction hash and the contract event reference come from the actual
> receipt. The backend does not trust the hash: it reads `auditExists` and
> `getAudit` from the contract and compares the digest, agent key and timestamp
> before it ever marks a record confirmed."

If a terminal is available, show the independent check:

```sh
cast call 0xeA9A5a50Ded88a110c0b12d6E6c8B161994c6E78 \
  "getAudit(bytes32)(bytes32,bytes32,uint64)" <auditKey> \
  --rpc-url https://beta-hub-8545.explorer-testnet.me
```

> "This is the same read done outside our application with Foundry, so the
> commitment is verifiable by anyone who knows the audit ID."

## 3:20–3:45 · Verify the digest

Click **Verify** on the same event.

> "Verification recomputes the SHA-256 of the stored report and compares it with
> the stored digest, and separately with the digest read back from the chain.
> The panel shows the scope explicitly: `onchain_and_offchain` here. It also
> states what a hash proves and what it does not."

## 3:45–4:15 · Revoke and show denial

In **Scoped permissions**, click **Revoke** on the `report:create` row. Then in
**Protected task** click **New key**, then **Execute task**.

> "After revocation the same request is denied by the backend, with a
> structured reason and the missing scope. The denial is itself audited, with
> no report and no chain commitment. Hiding a button would not be authorization;
> the server is what enforces it."

## 4:15–4:30 · Close

> "QuantTrust: verifiable agent identity, explicit owner-granted scopes,
> deny-by-default enforcement, and audit digests anchored on ME Network with
> independent readback. The contract is deployed on ME testnet, and every claim
> in this demo is backed by code, tests, or a real transaction. Thank you."

---

## Setup for recording

One command starts a clean environment (resets the demo database, starts the
backend with the live ME configuration and the Vite dev server, and stops any
leftover Vite for this project):

```sh
scripts/demo_setup.sh                 # live ME chain
QT_DEMO_CHAIN=mock scripts/demo_setup.sh   # fully local, no chain needed
```

It reads the testnet key from `backend/.env.testwallet` (never echoes it),
refuses to start if the RPC is not EVM chain ID `400`, warns when the test wallet
has no balance, prints the URL to open, and stops both servers on Ctrl-C.

Manual equivalent, if you prefer separate terminals:

1. Backend with a clean database and the live ME configuration:

   ```sh
   cd backend
   set -a && source .env.testwallet && set +a
   QT_DATABASE_URL="sqlite:////tmp/qt_demo_rec.db" \
   QT_CHAIN_ADAPTER=me_network \
   QT_EVM_RPC_URL=https://beta-hub-8545.explorer-testnet.me \
   QT_EVM_CHAIN_ID=400 \
   QT_EVM_CONTRACT_ADDRESS=0xeA9A5a50Ded88a110c0b12d6E6c8B161994c6E78 \
   QT_EVM_PRIVATE_KEY="$QT_TEST_WALLET_PRIVATE_KEY" \
   QT_ALLOW_LIVE_CHAIN_WRITE=true \
   QT_DEMO_OWNER_ID=demo-owner \
   uv run uvicorn app.main:app --port 8010
   ```
2. Frontend: `cd frontend && VITE_PROXY_TARGET=http://127.0.0.1:8010 npm run dev`
3. Fresh page, no other tabs, browser zoom ~100%, dark theme.

## What not to claim

- Do not say "verified on ME Network" for a `MOCK` anchor, or when the
  verification scope is `local_mock_and_offchain`.
- Do not show an explorer link: the transaction URL template is unconfirmed.
- Do not say the digest proves the report is correct: it proves integrity
  against a known digest.
- Do not say the timestamp is truthful: the writer asserts it.
- Do not describe the testnet deployment as production.
