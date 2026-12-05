# Hardware and software record

Each experiment ran its agents on one cloud server with one GPU; the extension and amendment 2 ran one after the other on the same
server. The table is read from the records each server returned; the serving-engine version and the model revisions are also in
`results/<experiment>/box-out/vllm-version.txt` and `model-revisions.txt` of the data record. The agent runs of amendment 5 also ran on
one NVIDIA A100-SXM4-80GB, as their job records show (`results/amendment5/scored/queue-G/done/`), but their output folder holds no
hardware dump, so the table has no row for them; the model-written versions of amendment 5 were written on another server with the same
GPU.

## Hardware

| Experiment | GPU | GPU memory | NVIDIA driver | CUDA (driver) | CPU | RAM | vLLM, PyTorch, CUDA runtime |
|---|---|---|---|---|---|---|---|
| Main study | 1 x NVIDIA A100-SXM4-80GB | 81,920 MiB | 595.91.07 | 13.2 | AMD EPYC 7513 32-Core Processor, 2 sockets x 32 cores x 2 threads (128 logical CPUs) | 503 GiB | vllm 0.32.0 torch 2.13.0+cu130 cuda 13.0 |
| Extension | 1 x NVIDIA A100-SXM4-80GB | 81,920 MiB | 595.91.07 | 13.2 | AMD EPYC 7513 32-Core Processor, 2 sockets x 32 cores x 2 threads (128 logical CPUs) | 503 GiB | vllm 0.32.0 torch 2.13.0+cu130 cuda 13.0 |
| Reasoning and added models (amendment 2) | 1 x NVIDIA A100-SXM4-80GB | 81,920 MiB | 595.91.07 | 13.2 | AMD EPYC 7513 32-Core Processor, 2 sockets x 32 cores x 2 threads (128 logical CPUs) | 503 GiB | vllm 0.32.0 torch 2.13.0+cu130 cuda 13.0 |
| Rewriting (amendment 3) | 1 x NVIDIA A100-SXM4-80GB | 81,920 MiB | 595.91.07 | 13.2 | AMD EPYC 7513 32-Core Processor, 2 sockets x 32 cores x 2 threads (128 logical CPUs) | 503 GiB | vllm 0.32.0 torch 2.13.0+cu130 cuda 13.0 |
| Failure modes (amendment 4) | 1 x NVIDIA A100-SXM4-80GB | 81,920 MiB | 595.91.07 | 13.2 | AMD EPYC 7513 32-Core Processor, 2 sockets x 32 cores x 2 threads (128 logical CPUs) | 503 GiB | vllm 0.32.0 torch 2.13.0+cu130 cuda 13.0 |
| Polarity | 1 x NVIDIA RTX PRO 6000 Blac... | 97,887 MiB | 580.95.05 | 13.0 | Intel(R) Xeon(R) 6767P, 2 sockets x 64 cores x 2 threads (256 logical CPUs) | 1007 GiB | vllm 0.32.0 torch 2.13.0+cu130 cuda 13.0 |

## Inference server

- Container image `vllm/vllm-openai:v0.32.0`; its digest, checked before the main study was fixed, was `sha256:befccf0e7e4089aa23926bb6f887a85c0d46c2a99e6de5c5ffdf5cb7957c5b34`. The models were served by
  vLLM's OpenAI-compatible server inside this image.
- Python 3.12, the image's own interpreter, which also ran the scorers and the frozen analyses on the server. Selected packages of the
  image: vllm 0.32.0, torch 2.13.0+cu130, transformers 5.19.0, triton 3.7.1, flashinfer-python 0.7.0.post1, tokenizers 0.23.3, safetensors 0.8.0, mistral-common 1.12.0, huggingface-hub 2.2.0, openai 3.35.1, numpy 2.2.6.
- Server settings (`code/box/serve.sh`; the same settings in `code/amend2/box/serve_new.sh`, `code/amend4/box/serve_added.sh` and
  `code/amend5/box/serve_writer.sh`): context of 65,536 tokens, GPU memory utilisation 0.92, sampling settings from each model's own
  generation configuration, native tool calling with the parser documented for each model (`openai` for gpt-oss; `qwen3_coder` with
  the `qwen3` reasoning parser for Qwen3.6; `gemma4` with the `gemma4` reasoning parser and vLLM's Gemma 4 tool template; `mistral` for
  Ministral; `phi4_mini_json` for Phi-4-mini).
- Request settings (`code/harness/models.json`, `code/amend2/harness/models-amend2.json`): at most 12,000 output tokens per turn, a seed
  for every run and turn, `tool_choice` auto. Reasoning: gpt-oss-120b at reasoning effort medium (low and high in amendment 2);
  Qwen3.6-35B-A3B and Gemma-4-26B-A4B with thinking on (off in amendment 2).

## Models

gpt-oss-120b, Qwen3.6-35B-A3B and Gemma-4-26B-A4B were the agents of every experiment; Ministral 3 14B and Phi-4-mini were added in
amendment 2 only. In amendment 5, these three models and Qwen3.6-27B and Gemma 4 31B wrote the second versions; their revisions are in
`code/amend5/OPEN-MODELS.md`. Revisions are the Hugging Face commit hashes, as each server recorded them after checking every file; the
per-file sizes and SHA-256 digests are in `code/box/model-files.json`, `code/amend2/box/model-files.json`,
`code/amend3/box/model-files.json` and `code/amend5/box/model-files.json`. The last column names the experiments whose server recorded
the model (the extension and amendment 2 shared a server, so their records list the same models).

| Repository | Revision | Files | Recorded by the server of |
|---|---|---|---|
| `google/gemma-4-26B-A4B-it` | `4d7ae4984b7db7de8f8457170b3f1a419ee76d52` | 10 | Main study, Extension, Reasoning and added models (amendment 2), Rewriting (amendment 3), Failure modes (amendment 4), Polarity |
| `microsoft/Phi-4-mini-instruct` | `cfbefacb99257ffa30c83adab238a50856ac3083` | 19 | Extension, Reasoning and added models (amendment 2) |
| `mistralai/Ministral-3-14B-Instruct-2512` | `29439f81c2be264d8d393273f99e7db9c0961120` | 10 | Extension, Reasoning and added models (amendment 2) |
| `openai/gpt-oss-120b` | `b5c939de8f754692c1647ca79fbf85e8c1e70f8a` | 24 | Main study, Extension, Reasoning and added models (amendment 2), Rewriting (amendment 3), Failure modes (amendment 4), Polarity |
| `Qwen/Qwen3.6-35B-A3B-FP8` | `c653bba46dfa06e9658dcc0b0dc87fe4685f14a2` | 54 | Main study, Extension, Reasoning and added models (amendment 2), Rewriting (amendment 3), Failure modes (amendment 4), Polarity |

Phi-4-mini-instruct was served in amendment 2 but failed the tool-calling gate on the development runs (no valid decision in 48 runs), so
it has no scored runs (`results/amendment2/gate-phi-4-mini.txt`).

## Library environments

- uv 0.11.3, from its release archive checked against `code/box/uv-0.11.3.sha256`.
- One virtual environment per library release, built on the server from the lock files `code/box/locks/*.txt` and
  `code/ext/box/locks/*.txt`; the first line of each lock is the `--exclude-newer` date its versions were resolved with. `REF` holds the
  packages of the second implementations and `HARNESS` the harness's own packages. In amendment 5, the written versions and the
  alternative libraries run in environments with their own lock files (`code/amend5/env/`).
- Python 3.12.13: HARNESS, P01-bad, P01-good, P02-bad, P02-good, P03-bad, P03-good, P04-bad, P04-good, P09-bad, P09-good, P10-bad, P10-good, P17-bad, P17-good, P18-bad, P18-good, P19-bad, P19-good, P20-bad, P20-good, P21-bad, P21-good, P22-bad, P22-good, P25-bad, P25-good, P26-bad, P26-good, REF; Python 3.11.15: P15-bad, P15-good, P16-bad, P16-good, P23-bad, P23-good, P24-bad, P24-good; Python 3.9.25: P11-bad, P11-good.
- Harness environment: anyio==4.16.0, certifi==2026.10.23, h11==0.16.0, httpcore==1.0.9, httpx==0.28.1, idna==3.20, typing-extensions==4.16.0 (resolved with `--exclude-newer` 2026-11-01).
- Model downloads: `huggingface_hub` 2.4.0 in a separate tool environment (`code/box/setup.sh`).
