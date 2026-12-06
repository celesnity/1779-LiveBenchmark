# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Primary: AI researchers and model labs.** They compare model scores on the 1779 IE/ME Reasoning Benchmark, read how the scores were produced, run the benchmark on their own model with the `livebench` CLI, and will later submit ranked results through GitHub pull requests.
- **Secondary: industrial and manufacturing engineers and leaders.** They want a plain reading of which models can carry an engineering method through a complete plant problem, and where they fail. They read the results after the researcher-grade table, not instead of it.

Confirmed by the user on 5 Dec 2026: "Both, researchers first".

## Product Purpose

1779 Live Benchmark publishes 1779 Lab's public benchmarks for industrial and manufacturing reasoning: the datasets (on Hugging Face), the model results, and the tooling to reproduce and score runs. The first release is the 1779 IE/ME Reasoning Benchmark v1.0.0. Success means a researcher can trust a score, see exactly how it was made, and reproduce it; and an engineer can tell what the scores mean for real plant work.

## Positioning

An industrial-engineering benchmark that grades whole problems, not single numbers: a question earns credit only when every requested part is correct, so "right parts, wrong answer" is visible. Every result is pinned to a dataset revision, checksums and a grading protocol.

## Operating Context

- Static Astro site deployed to GitHub Pages from `main`; data comes from `web/src/generated/catalog.json`, exported from validated results with `livebench export-catalog`.
- The CLI (`uv run livebench ...`) runs, dry-runs and scores the benchmark; README and CONTRIBUTING hold the procedures.
- The benchmark report lives on docs.celesnity.com; the dataset on Hugging Face (`1779-lab/1779-IE-ME-Reasoning-Benchmark`).

## Capabilities and Constraints

- One benchmark today (448 questions; dev 96, eval 352; 22 topics; 1,602 answer parts), four published baselines. Built to grow to more releases and many models.
- Metrics: whole-question accuracy (primary), fully correct count, part accuracy (judge), part accuracy (numeric), trap follows (lower is better), median and P95 response time; per-topic numeric accuracy.
- Ranked submissions are pending the official grading procedure; the site must say so and must not imply submissions are open.
- Multiple grading protocols can exist per release; baselines use the published protocol.
- Two visual versions are being built on separate branches: v1 in the celesnity-docs design system, v2 in the celesnity.com home design system.

## Brand Commitments

- Celesnity is the company; 1779 Lab is its research laboratory (site copy uses "1779 Lab").
- Claims stay precise: report exactly what was measured, with the protocol and sample size; no hype.
- Benchmark name: "1779 IE/ME Reasoning Benchmark". Do not name the source textbook.

## Evidence on Hand

- Results and metadata: `web/src/generated/catalog.json` (four baselines: Claude Sonnet 5.5, Claude Haiku 5.5, GPT-6 Luna, Gemma 4 E4B).
- Release notes and methodology: `web/src/content/1779-ie-me-reasoning-benchmark/1.0.0.md`.
- No per-item results ship to the site; no confidence intervals are published in the source data (any interval shown must be computed and labelled as such).
- No customer logos, testimonials or adoption numbers exist; do not invent them.

## Product Principles

1. Trust comes from showing how a number was made, next to the number.
2. Researchers first: the ranking table is the first thing that works.
3. Every score is reproducible: link the dataset revision, protocol and command.
4. Say what is pending plainly; never imply an open process that is not open.
5. Translate for engineers without diluting the measurement.

## Accessibility & Inclusion

WCAG 2.1 AA; sortable tables usable by keyboard; charts carry text equivalents; no horizontal page overflow on a 390px phone (existing Playwright tests enforce this).
