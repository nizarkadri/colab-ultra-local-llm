# colab-ultra-local-llm

Run private, OpenAI-compatible open-weight LLMs — including **standard, abliterated, and uncensored** checkpoints up to 96 GB VRAM on **NVIDIA RTX PRO 6000 Blackwell** G4, H100 80 GB, or A100 80 GB — on **Google Colab** using the monthly compute units bundled with **Google AI Ultra**, with two-stage Google Drive → NVMe caching, cached CUDA binaries, and end-to-end encrypted SSH port-forwarding straight to `http://127.0.0.1:8000/v1` (zero `ngrok` or public tunnels).

Companion repository for the 3-part engineering series on **nizarsway.com**:
1. [Part 1 — You're Paying for a 96 GB Blackwell GPU Inside Google AI Ultra (And Almost Nobody Uses It)](https://nizarsway.com/blog/gemini-ultra-free-96gb-gpu-local-llms)
2. [Part 2 — 105 Tokens/Sec on a 180B Model: Running Giant Open-Weight LLMs on Colab's 96 GB Blackwell GPU](https://nizarsway.com/blog/180b-moe-local-llm-colab-blackwell-speedups)
3. [Part 3 — Zero-Tunnel Private AI: Wire Colab's 96 GB GPU Straight to Localhost (SSH, Tailscale & ComfyUI Bonus)](https://nizarsway.com/blog/private-colab-llm-ssh-tailscale-comfyui)

---

## One-Click Launch in Google Colab

| Notebook | Purpose | Launch |
| --- | --- | --- |
| **`notebooks/colab_llm_server.ipynb`** | Auto-detects GPU VRAM (`G4 96 GB`, `H100/A100 80 GB`, or `L4 24 GB`), guards against silent downgrades, syncs weights from Drive → local NVMe, and serves an OpenAI-compatible API on `127.0.0.1:8000`. | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/nizarkadri/colab-ultra-local-llm/blob/main/notebooks/colab_llm_server.ipynb) |
| **`notebooks/stage_models_cpu.ipynb`** | Stage 50–130 GB Hugging Face models into your bundled 20–30 TB Google Drive on a **`0.08 units/hr` CPU-only VM** (140× cheaper than burning a G4 GPU for downloads). | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/nizarkadri/colab-ultra-local-llm/blob/main/notebooks/stage_models_cpu.ipynb) |

---

## Repository Layout

```text
colab-ultra-local-llm/
├── notebooks/
│   ├── colab_llm_server.ipynb   # Main GPU inference notebook (llama-server GGUF + vLLM BF16)
│   └── stage_models_cpu.ipynb   # 0.08 CCU/hr CPU-VM Hugging Face -> Google Drive stager
├── scripts/
│   ├── provision_gpu.py         # Headless google-colab-cli GPU provisioner + VRAM guard + --wait retry loop
│   └── tunnel.sh                # One-time SSH config generator + multiplexed (:8000 + :8188) auto-reconnecting tunnel
├── docs/
│   └── ssh_and_tailscale.md     # End-to-end encrypted SSH ProxyCommand, WSL2 ADC fix, and Tailscale Serve guide
├── LICENSE
└── README.md
```

---

## Quick Start (3 Steps)

### 1. Stage your model once on a CPU VM (optional, recommended for 50+ GB models)
Open [`notebooks/stage_models_cpu.ipynb`](https://colab.research.google.com/github/nizarkadri/colab-ultra-local-llm/blob/main/notebooks/stage_models_cpu.ipynb) on a **CPU-only** Colab runtime (`0.08 units/hr`), set `REPO_ID` (e.g., `Qwen/Qwen3-32B` or any GGUF repo), and run all cells. Your weights are now permanently cached in `MyDrive/llm_models/`.

### 2. Boot the GPU inference server in Colab
Open [`notebooks/colab_llm_server.ipynb`](https://colab.research.google.com/github/nizarkadri/colab-ultra-local-llm/blob/main/notebooks/colab_llm_server.ipynb), select **Runtime → Change runtime type → G4 (96 GB)**, **H100 (80 GB)**, or **A100 (80 GB High-RAM)**, enable **Background execution**, and run Cells 1–4.

- **Privacy defaults:** Server binds strictly to `127.0.0.1:8000`, requires a persisted random API key stored in `MyDrive/llm_models/.api_key` (`chmod 600`), and disables prompt logging (`--log-disable` / `--disable-log-requests`).
- **Cached CUDA binary:** On G4, `llama-server` is compiled once and archived to `MyDrive/llm_models/.bin/llama_g4_bin.tar.gz` (~39 MB), skipping the ~2.2-minute CMake build on future sessions.

### 3. Connect privately from your laptop via SSH (zero ngrok)
Install [`google-colab-cli`](https://github.com/googlecolab/google-colab-cli) on macOS, Linux, or Windows WSL2:

```bash
uv tool install google-colab-cli

# Generate SSH key & print your ~/.ssh/config block (User root + absolute .pub path)
bash scripts/tunnel.sh --setup

# Provision a G4 (or use --fallback for H100/A100-80GB, --wait to retry during peak hours)
python3 scripts/provision_gpu.py --fallback --wait

# Start multiplexed end-to-end encrypted SSH forward (:8000 LLM + :8188 ComfyUI)
bash scripts/tunnel.sh
```

Verify locally:

```bash
curl -H "Authorization: Bearer <YOUR_API_KEY>" http://127.0.0.1:8000/v1/models
```

See [docs/ssh_and_tailscale.md](docs/ssh_and_tailscale.md) for headless WSL2 ADC authentication, multi-account `CLOUDSDK_CONFIG` isolation, Tailscale WireGuard sharing across devices, and IDE/agent configuration.

---

## Official Google Documentation

- [Google AI Plans (Google One)](https://one.google.com/about/google-ai-plans/)
- [Google Colab Pricing & Compute Units](https://colab.research.google.com/signup)
- [Google Colaboratory Official FAQ](https://research.google.com/colaboratory/faq.html)
- [Google Cloud Accelerator-Optimized Machines (G4 RTX PRO 6000 / H100 / A100)](https://cloud.google.com/compute/docs/accelerator-optimized-machines)
- [Official `google-colab-cli` Repository](https://github.com/googlecolab/google-colab-cli)
- [Google Cloud Application Default Credentials (ADC)](https://cloud.google.com/docs/authentication/application-default-credentials)

## License

MIT — see [LICENSE](LICENSE).
