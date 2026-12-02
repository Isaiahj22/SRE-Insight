#!/bin/bash
set -Eeuo pipefail
umask 077
: "${VNC_PASSWORD:?Set VNC_PASSWORD using prepare.py}"
: "${REALLM_ASSIGNED_BINARY:?Missing assigned binary}"
mkdir -p "$HOME/reallm_logs" "$HOME/project"
test -w "$HOME/reallm_logs" && test -w "$HOME/project"
test -r "/challenge/$REALLM_ASSIGNED_BINARY"
pids=()
cleanup() {
  for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done
  wait || true
}
trap cleanup EXIT
trap 'exit 143' TERM
trap 'exit 130' INT
Xvfb "$DISPLAY" -screen 0 1600x1000x24 -nolisten tcp &
pids+=("$!")
for i in $(seq 1 100); do
  if xdpyinfo -display "$DISPLAY" >/dev/null 2>&1; then break; fi
  sleep .1
done
xdpyinfo -display "$DISPLAY" >/dev/null
(while true; do fluxbox || true; sleep 1; done) &
pids+=("$!")
x11vnc -storepasswd "$VNC_PASSWORD" "$HOME/.vncpass" >/dev/null
x11vnc -noxdamage -display "$DISPLAY" -localhost -rfbport 5900 -forever -shared -rfbauth "$HOME/.vncpass" &
pids+=("$!")
websockify --web=/usr/share/novnc 0.0.0.0:6080 127.0.0.1:5900 &
pids+=("$!")
python /usr/local/bin/reallm-launch.py &
pids+=("$!")
wait -n "${pids[@]}"
