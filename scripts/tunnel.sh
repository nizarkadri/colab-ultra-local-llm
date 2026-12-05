#!/usr/bin/env bash
# End-to-end encrypted multiplexed SSH tunnel to Google Colab (:8000 LLM + :8188 ComfyUI)
# Avoids third-party public tunnels (ngrok/Pinggy) and the single-tunnel HTTP 429 limit.
set -euo pipefail

HOST_ALIAS="${COLAB_SSH_ALIAS:-colab-llm}"
SESSION="${COLAB_SESSION:-llm-host}"
KEY_PATH="${COLAB_SSH_KEY:-$HOME/.ssh/colab_ed25519}"
LLM_PORT="${COLAB_LLM_PORT:-8000}"
COMFY_PORT="${COLAB_COMFY_PORT:-8188}"

# Preserve isolated ADC credentials if configured
if [ -f "$HOME/.config/gcloud-colab/application_default_credentials.json" ]; then
  export CLOUDSDK_CONFIG="$HOME/.config/gcloud-colab"
fi

if [[ "${1:-}" == "--setup" ]]; then
  COLAB_BIN="$(command -v colab || echo "$HOME/.local/bin/colab")"
  if [ ! -f "$KEY_PATH" ]; then
    mkdir -p "$(dirname "$KEY_PATH")"
    ssh-keygen -t ed25519 -f "$KEY_PATH" -N ""
  fi
  AUTH_FLAG=""
  if [ -f "$HOME/.config/gcloud-colab/application_default_credentials.json" ] || [ -f "$HOME/.config/gcloud/application_default_credentials.json" ]; then
    AUTH_FLAG="--auth=adc "
  fi
  cat <<EOF

Add the following block to ~/.ssh/config (note: User root and absolute .pub path are required):

Host ${HOST_ALIAS}
    User root
    IdentityFile ${KEY_PATH}
    ProxyCommand ${COLAB_BIN} ${AUTH_FLAG}ssh --proxy-mode -s ${SESSION} -i ${KEY_PATH}.pub
    StrictHostKeyChecking no
    UserKnownHostsFile /dev/null
    ServerAliveInterval 30
    ServerAliveCountMax 3

EOF
  exit 0
fi

echo "Starting auto-reconnecting encrypted SSH tunnel to '${HOST_ALIAS}'..."
echo "  LLM API:  http://127.0.0.1:${LLM_PORT}/v1"
echo "  ComfyUI:  http://127.0.0.1:${COMFY_PORT}"
echo "Press Ctrl+C to stop."

while true; do
  ssh -N \
    -o ExitOnForwardFailure=yes \
    -L "127.0.0.1:${LLM_PORT}:127.0.0.1:${LLM_PORT}" \
    -L "127.0.0.1:${COMFY_PORT}:127.0.0.1:${COMFY_PORT}" \
    "${HOST_ALIAS}" || true
  echo "[tunnel] Disconnected — reconnecting in 5s..."
  sleep 5
done
