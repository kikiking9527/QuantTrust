#!/usr/bin/env bash
# Start a clean QuantTrust demo environment for recording or reviewing.
#
#   scripts/demo_setup.sh                 # live ME chain (needs test wallet + contract)
#   QT_DEMO_CHAIN=mock scripts/demo_setup.sh   # fully local, no chain needed
#
# It resets the demo database, starts the backend and the Vite dev server, and
# waits. Ctrl-C stops both. Nothing is written to ME Network by this script
# itself; the app only broadcasts when you execute a task in the UI.
#
# Overridable: BACKEND_PORT, FRONTEND_PORT, QT_DEMO_CHAIN, QT_DEMO_DB,
# QT_EVM_CONTRACT_ADDRESS, QT_EVM_RPC_URL.
#
# The test wallet key is read from backend/.env.testwallet and is never echoed.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"
CHAIN="${QT_DEMO_CHAIN:-live}"
DB_PATH="${QT_DEMO_DB:-/tmp/qt_demo_rec.db}"
LOG_DIR="${QT_DEMO_LOG_DIR:-/tmp}"
RPC_URL="${QT_EVM_RPC_URL:-https://beta-hub-8545.explorer-testnet.me}"
# Recorded testnet deployment (ephemeral: the testnet may reset). Override it
# with QT_EVM_CONTRACT_ADDRESS when you deploy a fresh one.
CONTRACT="${QT_EVM_CONTRACT_ADDRESS:-0xeA9A5a50Ded88a110c0b12d6E6c8B161994c6E78}"

BACKEND_PID=""
FRONTEND_PID=""

say() { printf '%s\n' "$*"; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

pick_port() {
  python3 - "$1" <<'PY'
import socket, sys
start = int(sys.argv[1])
for port in range(start, start + 20):
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            continue
    print(port)
    break
else:
    raise SystemExit(f"no free port near {start}")
PY
}

evm_call() {
  # evm_call <method> <params-json>
  # Runs under the backend's Python: the system Python 3.9 uses LibreSSL, which
  # cannot complete the TLS handshake with the ME RPC endpoint. The public
  # endpoint occasionally drops a TLS connection, so retry briefly.
  ( cd "$ROOT/backend" && uv run python - "$RPC_URL" "$1" "$2" <<'PY'
import json, sys, time, urllib.request
rpc, method, params = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
last: Exception | None = None
for attempt in range(3):
    try:
        req = urllib.request.Request(rpc, data=body, headers={"content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.load(resp)
        if "error" in payload:
            raise SystemExit(f"RPC error: {payload['error']}")
        print(payload["result"])
        break
    except SystemExit:
        raise
    except Exception as exc:  # transient TLS/connection errors
        last = exc
        time.sleep(2)
else:
    raise SystemExit(f"RPC unreachable after 3 attempts: {type(last).__name__}: {last}")
PY
  )
}

cleanup() {
  trap - EXIT INT TERM
  say ""
  say "Stopping demo servers…"
  [ -n "$FRONTEND_PID" ] && kill "$FRONTEND_PID" 2>/dev/null || true
  [ -n "$BACKEND_PID" ] && kill "$BACKEND_PID" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

command -v uv >/dev/null || die "uv is required (backend)"
command -v npm >/dev/null || die "npm is required (frontend)"

BACKEND_PORT="$(pick_port "$BACKEND_PORT")"
FRONTEND_PORT="$(pick_port "$FRONTEND_PORT")"

say "QuantTrust demo environment"
say "  chain          : $CHAIN"
say "  database       : $DB_PATH (reset)"
say "  backend        : http://127.0.0.1:$BACKEND_PORT"
say "  frontend       : http://127.0.0.1:$FRONTEND_PORT"
say "  logs           : $LOG_DIR/qt_demo_backend.log, $LOG_DIR/qt_demo_frontend.log"
say ""

# --- backend -----------------------------------------------------------------

cd "$ROOT/backend"

if [ "$CHAIN" = "live" ]; then
  [ -f .env.testwallet ] || die "backend/.env.testwallet is missing (dedicated testnet key)"
  set -a
  # shellcheck disable=SC1091
  . ./.env.testwallet
  set +a
  [ -n "${QT_TEST_WALLET_PRIVATE_KEY:-}" ] || die "QT_TEST_WALLET_PRIVATE_KEY is not set in .env.testwallet"

  chain_id="$(evm_call eth_chainId '[]')"
  chain_id=$((chain_id))
  [ "$chain_id" -eq 400 ] || die "RPC reports chain ID $chain_id; refusing to run a demo against an unknown chain"
  balance="$(evm_call eth_getBalance "[\"${QT_TEST_WALLET_ADDRESS:-0x0000000000000000000000000000000000000000}\", \"latest\"]")"
  say "  chain ID 400 OK · test wallet ${QT_TEST_WALLET_ADDRESS:-?} · balance $((balance)) wei"
  [ "$((balance))" -gt 0 ] || say "  warning: zero balance — the anchor step will stay offchain until the faucet funds it"

  export QT_CHAIN_ADAPTER=me_network
  export QT_EVM_RPC_URL="$RPC_URL"
  export QT_EVM_CHAIN_ID=400
  export QT_EVM_CONTRACT_ADDRESS="$CONTRACT"
  export QT_EVM_PRIVATE_KEY="$QT_TEST_WALLET_PRIVATE_KEY"
  export QT_ALLOW_LIVE_CHAIN_WRITE=true
else
  export QT_CHAIN_ADAPTER=mock
  export QT_ALLOW_MOCK_CHAIN=true
  unset QT_EVM_RPC_URL QT_EVM_CHAIN_ID QT_EVM_CONTRACT_ADDRESS QT_EVM_PRIVATE_KEY 2>/dev/null || true
fi

export QT_DATABASE_URL="sqlite:///$DB_PATH"
export QT_DEMO_OWNER_ID=demo-owner

rm -f "$DB_PATH"
uv run uvicorn app.main:app --port "$BACKEND_PORT" --log-level warning \
  >"$LOG_DIR/qt_demo_backend.log" 2>&1 &
BACKEND_PID=$!

for _ in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:$BACKEND_PORT/health" >/dev/null 2>&1; then
    break
  fi
  kill -0 "$BACKEND_PID" 2>/dev/null || die "backend exited; see $LOG_DIR/qt_demo_backend.log"
  sleep 0.5
done
curl -fsS "http://127.0.0.1:$BACKEND_PORT/health" >/dev/null || die "backend did not become healthy"
say "  backend healthy"
[ "$CHAIN" = "live" ] && say "  contract       : $CONTRACT"
say ""

# --- frontend ----------------------------------------------------------------

cd "$ROOT/frontend"
[ -d node_modules ] || npm install

# Vite refuses to start twice for the same project (shared dependency cache),
# and a leftover dev server from earlier work would block the demo. Stop only
# Vite processes belonging to THIS project, and say so.
STALE_PIDS="$(pgrep -f "$ROOT/frontend/node_modules/.bin/vite" 2>/dev/null || true)"
if [ -n "$STALE_PIDS" ]; then
  say "  stopping existing Vite dev server(s) for this project: $(echo $STALE_PIDS)"
  # shellcheck disable=SC2086
  kill $STALE_PIDS 2>/dev/null || true
  sleep 1
  # shellcheck disable=SC2086
  kill -9 $STALE_PIDS 2>/dev/null || true
fi

VITE_PROXY_TARGET="http://127.0.0.1:$BACKEND_PORT" npm run dev -- \
  --port "$FRONTEND_PORT" --strictPort \
  >"$LOG_DIR/qt_demo_frontend.log" 2>&1 &
FRONTEND_PID=$!

for _ in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:$FRONTEND_PORT/" >/dev/null 2>&1; then
    break
  fi
  kill -0 "$FRONTEND_PID" 2>/dev/null || die "frontend exited; see $LOG_DIR/qt_demo_frontend.log"
  sleep 0.5
done

say "Ready: open http://127.0.0.1:$FRONTEND_PORT/  (Ctrl-C to stop)"
wait
