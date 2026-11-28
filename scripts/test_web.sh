#!/usr/bin/env bash
# Starts the server on a spare port, runs the WebSocket smoke test, stops the server.
cd "$(dirname "$0")/.."
PORT=8199
build/nbodyforge_server --port $PORT --web web > /tmp/nbf_server.log 2>&1 &
PID=$!
sleep 1
python3 tests/ws_smoke.py $PORT
RC=$?
kill $PID 2>/dev/null
exit $RC
