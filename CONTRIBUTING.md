# Contributing to 1779 Live Benchmark

Use a GitHub pull request for code, benchmark releases, or ranked model results. Include a description of the change and the checks you ran.

## Ranked model results

You can [grade a saved run](README.md#judge-a-saved-run) now. Ranked IE/ME submissions open when a standard judge configuration is set. The ranking cohort is the full, pinned 448-question release. The evaluator writes the grading protocol, evaluator version, judge settings, aggregate scores, and one grade per item to `evaluation.json`.

1. Follow the [quickstart](README.md#quickstart) and complete the full run. Record the model identifier and version, provider, and generation settings. Keep reference answers, prior responses, and engineering verification context out of the model input.
2. Run `livebench eval --run-dir runs/MY-RUN --judge-model YOUR_JUDGE_MODEL` with the ranking configuration once announced. Review the result and confirm all 448 responses and grades are present.
3. Publish `responses.jsonl` and `evaluation.json` in a public Hugging Face repository or on raw GitHub. Link the files at the full 40-character commit SHA. Review the evidence and metadata for any private content before publishing. The runner saves the worked answer and normalized usage.
4. Generate the small summary and open a PR to `main` with that JSON file and the evidence links. Use the exact output path and keep the large evidence files in their public artifact repository.

```bash
uv run --locked livebench submission prepare \
  --run-dir runs/MY-RUN \
  --out results/1779-ie-me-reasoning-benchmark/1.0.0/full/submissions \
  --name 'My model' --provider 'My provider' \
  --responses-url "$COMMIT_PINNED_RESPONSES_URL" \
  --grades-url "$COMMIT_PINNED_GRADES_URL"
uv run --locked livebench submission validate
```

CI validates the committed summaries offline. Maintainers download the referenced files, check the scores and provenance, and verify that the public evidence covers the full dataset. Given the downloaded files, run the same evidence check locally.

```bash
uv run --locked livebench submission verify-evidence PATH_TO_SUMMARY \
  --responses PATH_TO_RESPONSES --grades PATH_TO_EVALUATION
```

Distinct model configurations appear as separate results. A correction to the same configuration and grading protocol updates its existing summary. Merged summaries feed the next Pages deployment.

## Add a benchmark or evaluator

Add a versioned manifest with the Hub dataset, immutable revision, file checksums, splits, metric definitions, and ranking cohort. Implement a dataset adapter that loads the benchmark's typed rows and builds its model prompt. Register the release and its default version in `builtin_registry()`. Add release content at `web/src/content/<benchmark>/<version>.md` and validated public results under `results/<benchmark>/<version>/<ranking-split>/`.

For an official evaluator, implement the `Evaluator` protocol in `src/livebench/registry.py` and inject it into the benchmark release. It receives the run, reference items, canonical-order responses, and the response checksum. Return one grade per item plus the declared aggregate metrics and optional topics. Use the published baseline protocol ID only if the scores are comparable. Use a distinct ID for an incompatible scoring method. Preserve approved historical protocol and evaluator version pairs in the release registry when updating an evaluator.

```bash
uv sync --locked
uv run --locked ruff check src tests
uv run --locked mypy
uv run --locked pytest
uv run --locked livebench export-catalog --out web/src/generated/catalog.json
npm --prefix web ci
npm --prefix web run check
npm --prefix web test
npm --prefix web run build
cd web
npx playwright install chromium
npm run test:browser
```
