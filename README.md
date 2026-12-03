# 1779 Live Benchmark

Public datasets, model results, and benchmark tooling from [1779 Lab at Celesnity](https://celesnity.com/1779).

The first release is the **1779 IE/ME Reasoning Benchmark v1.0.0**. Its leaderboard covers the full 448 questions and includes four published baselines. You can run the dataset today. Ranked result PRs open when the official evaluator is integrated.

[Benchmark report](https://docs.celesnity.com/newcomen/benchmarks/ie-me-reasoning-benchmark/) · [Hugging Face dataset](https://huggingface.co/datasets/1779-lab/1779-IE-ME-Reasoning-Benchmark) · [Contributing](CONTRIBUTING.md)

## Quickstart

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run these commands from the repository root. The project pins a Python version and locks its dependencies.

```bash
uv sync --locked --no-dev
uv run --locked --no-dev livebench list
uv run --locked --no-dev livebench fetch 1779-ie-me-reasoning-benchmark --version 1.0.0
uv run --locked --no-dev livebench run 1779-ie-me-reasoning-benchmark --split dev \
  --backend ollama --model qwen3:8b --out runs/quickstart --dry-run
```

A dry run downloads or reads the selected dataset, verifies the checksum, and validates the rows and run settings. It can be run without model credentials or Ollama. For inference, start Ollama, pull the chosen model, and drop `--dry-run`. Hosted endpoints take credentials from environment variables.

| Backend | Configuration |
| --- | --- |
| Ollama | `--backend ollama --model MODEL`. Defaults to `http://localhost:11434`. An authenticated endpoint can use `API_KEY`. |
| OpenAI-compatible | `--backend openai --model MODEL`. Defaults to `https://api.openai.com/v1` and reads `OPENAI_API_KEY` or `API_KEY`. Set `--endpoint` to another Chat Completions base URL. |
| Anthropic | `--backend anthropic --model MODEL`. Reads `ANTHROPIC_API_KEY` or `API_KEY`, plus optional `ANTHROPIC_WORKSPACE_ID`. Use `--adaptive-thinking` for a compatible model. |

The full run is the default. Set `--split dev` for 96 questions or `--split eval` for 352. Those splits are available for local work. Pin `--version 1.0.0` for reproducibility. To reuse an original release file use `--dataset-file PATH`, or use `--offline` after fetching into the Hugging Face cache. See `livebench run --help` for concurrency, timeout, reasoning effort, and token limits.

```bash
uv run --locked --no-dev livebench run 1779-ie-me-reasoning-benchmark --version 1.0.0 \
  --backend ollama --model qwen3:8b --out runs/ollama-full
uv run --locked --no-dev livebench eval --run-dir runs/ollama-full
```

The runner writes `run.json` and `responses.jsonl` under the output directory. Reuse the command and output directory to resume after an interruption or provider failure. Give a changed model or configuration a new directory. Today `eval` reports that the official evaluator is pending. Keep the completed run for evaluation when the evaluator ships. Then follow [CONTRIBUTING.md](CONTRIBUTING.md) to publish a result.

## Repository and website

| Path | Purpose |
| --- | --- |
| `src/livebench/` | CLI, contracts, model providers, and benchmark adapters |
| `results/` | Versioned public result summaries and baseline provenance |
| `web/` | Static Astro site |
| `tests/` | Python contract, provider, and publication tests |

Install the Node version in `.node-version` and generate the site catalog from the validated results before starting Astro.

```bash
uv sync --locked
uv run --locked livebench export-catalog --out web/src/generated/catalog.json
npm --prefix web ci
npm --prefix web run dev
```

For a production build use `npm --prefix web run build`. GitHub Pages deploys the static build from `main` after checks pass. A maintainer sets **Settings → Pages → Build and deployment → Source → GitHub Actions** once. The workflow reads the configured site origin and base path from Pages. The default project URL is expected to be `https://celesnity.github.io/1779-LiveBenchmark/` after the initial deployment.

## License

The repository code is [Apache-2.0](LICENSE). The original IE/ME dataset is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and should be attributed to 1779 Lab and the *1779 IE/ME Reasoning Benchmark*. Dataset files are distributed on Hugging Face.
