# 1779 Live Benchmark

Public datasets, model results, and benchmark tooling from [1779 Lab at Celesnity](https://celesnity.com/1779).

The first release is the **1779 IE/ME Reasoning Benchmark v1.0.0**. Its leaderboard covers the full 448 questions and includes four published baselines. You can run your model, produce the source numeric report, and score saved responses with a judge you configure. Ranked submissions are pending the official grading procedure.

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
  --backend ollama --model gemma4:e4b --workers 4 --num-ctx 65536 \
  --max-output-tokens 32000 --out runs/gemma4-full
```

The runner writes `run.json` and `responses.jsonl` under the output directory. Reuse the command and output directory to resume after an interruption or provider failure. Give a changed model or configuration a new directory.

The archived hosted runs use four workers, medium reasoning effort, and a 32,000-token output limit. Use the exact model ID, select `--backend openai` or `--backend anthropic`, and pass `--workers 4 --reasoning-effort medium --max-output-tokens 32000`. The Anthropic runs use adaptive thinking, which is enabled by the reasoning-effort option.

## Score a saved run

### Judge with an LLM

Choose a versioned judge model and set `JUDGE_API_KEY` if its endpoint requires authentication. The evaluator reports both [leaderboard accuracy](https://docs.celesnity.com/newcomen/benchmarks/ie-me-reasoning-benchmark/#methodology) and [worked-solution scores](https://huggingface.co/datasets/1779-lab/1779-IE-ME-Reasoning-Benchmark#judging-and-scores).

```bash
uv run --locked --no-dev livebench eval --run-dir runs/gemma4-full \
  --judge-backend openai --judge-model YOUR_JUDGE_MODEL \
  --judge-reference-steps runs/ie-me-full-reference-steps.json
```

The evaluator creates three to eight key steps for each question from its worked reference, before grading candidate responses. Reuse the same reference plan and judge settings across the models you compare. With no explicit plan path, a plan is shared by runs under the same parent directory for the same release, split, and judge configuration.

- **Leaderboard accuracy.** The [grading prompt](src/livebench/benchmarks/ie_me/judge_prompt.md) checks each answer part independently. A question earns whole-question credit when every requested part is correct. The numeric parser also reports a separate part accuracy check.
- **Worked score.** The score is `0.4 × final-part score + 0.3 × (method agreement / 2) + 0.3 × step coverage`. The evaluation records each question's score and verdict, the mean worked score on a 0–1 scale, and any items flagged for review.
- **Trap diagnostic.** The [trap prompt](src/livebench/benchmarks/ie_me/trap_prompt.md) runs separately. The grading prompt receives the references and the candidate response with the trap fields withheld.

Use `--judge-backend anthropic` or `--judge-backend ollama` for those providers. Use `--judge-endpoint` or `JUDGE_BASE_URL` for a custom URL. The command writes `evaluation.json` with the decisions, reasons, judge settings, and checksums of the prompts and reference plan. Rerun with the same configuration to reuse completed judgments in `judge-progress/`.

These evaluations use the `ieme-report-worked-v1` protocol. Published baselines remain in their historical protocol. Ranked submissions are pending a standard judge configuration.

### Run the numeric check or import grades

The numeric report uses the same final-answer parser, relative tolerance, chapter aggregation, and latency statistics as `script/chapter_accuracy.py` and `script/cal_latency.py` in the source benchmark.

```bash
uv run --locked --no-dev livebench eval --run-dir runs/gemma4-full --numeric-only
```

This writes `numeric-report.json`. The parser reads the last `Final answer:` block. It compares numeric answer parts in the expected units, with the source handling for fractions and percentages. Only questions with entirely numeric answer keys count toward numeric whole-question accuracy. Use `--dataset-file PATH` to select a local copy of the pinned split.

If you already have source-format judge grades, import them for a completed run:

```bash
uv run --locked --no-dev livebench eval --run-dir runs/gemma4-full --grades-file grades.json
```

The grade file is a JSON array with one entry per answer, each containing `id`, `parts_correct`, and `parts_total`. The import checks coverage and part counts, then writes `evaluation.json` with a checksum of the supplied grades.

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

### Cloud Run

The root `Dockerfile` generates the catalog, builds the site, and serves the static files with nginx as a non-root user on Cloud Run's `PORT` (default `8080`). A Cloud Build GitHub trigger on `main` runs the checked-in `cloudbuild.yaml`, which builds the image, pushes it to Artifact Registry, and deploys it to the `celesnity-livebench` service.

```bash
docker build --build-arg SITE_URL=http://localhost:8080 -t celesnity-livebench:local .
docker run --rm -p 8080:8080 celesnity-livebench:local
```

See [docs/develop/cloud-run.mdx](docs/develop/cloud-run.mdx) for the image, the build substitutions, the one-time Google Cloud setup, verification, and rollback.

## License

The repository code is [Apache-2.0](LICENSE). The original IE/ME dataset is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and should be attributed to 1779 Lab and the *1779 IE/ME Reasoning Benchmark*. Dataset files are distributed on Hugging Face.
