# Zero-Tunnel SSH & Tailscale Setup Guide

Connect your local IDE, coding agents, and secondary devices directly to your Google Colab GPU without exposing a public URL or terminating TLS on a third-party tunnel server.

---

## 1. Install `google-colab-cli`

```bash
uv tool install google-colab-cli
```

### Headless Linux / WSL2 Authentication (ADC Fix)
Headless WSL2 has no D-Bus OS keyring, so standard `colab login` may fail to persist tokens. Use **Google Cloud Application Default Credentials (ADC)** in an isolated config directory so switching `gcloud` accounts for other projects never clobbers your Colab Ultra credentials:

```bash
mkdir -p ~/.config/gcloud-colab
CLOUDSDK_CONFIG=~/.config/gcloud-colab gcloud auth application-default login
CLOUDSDK_CONFIG=~/.config/gcloud-colab colab --auth=adc usage
```

---

## 2. Configure SSH Proxy Mode

Run the helper script to generate an Ed25519 key and print the exact `~/.ssh/config` block:

```bash
bash scripts/tunnel.sh --setup
```

Paste the printed `Host colab-llm` block into `~/.ssh/config`. Keep both **`User root`** and the **absolute path** to your `.pub` key intact.

---

## 3. Start the Multiplexed Tunnel

`google-colab-cli` permits only **one** active `colab ssh` tunnel per runtime (opening a second returns HTTP `429`). Forward both `:8000` (LLM) and `:8188` (ComfyUI) over a single SSH session:

```bash
bash scripts/tunnel.sh
```

Verify locally:

```bash
curl -H "Authorization: Bearer <YOUR_API_KEY>" http://127.0.0.1:8000/v1/models
```

---

## 4. Optional: Share Privately Across Devices with Tailscale

On an always-on home hub (e.g., macOS kept awake on AC power with `caffeinate -dimsu`), expose `localhost:8000` strictly over your private WireGuard tailnet:

```bash
tailscale serve --bg 8000
```

Your other laptops or phones can now target `https://<hub-name>.<tailnet>.ts.net/v1` using your persisted session API key.

---

## 5. Connect OpenAI-Compatible Clients & Coding Agents

```json
{
  "provider": "openai-compatible",
  "baseUrl": "http://127.0.0.1:8000/v1",
  "apiKey": "<YOUR_PERSISTED_API_KEY>",
  "model": "local-llm",
  "contextWindow": 262144
}
```
