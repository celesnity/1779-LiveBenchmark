# 1779-LiveBenchmark

## Docs

Technical docs live in `docs/` (Fumadocs: MDX pages, navigation in `meta.json` files) and are published to
plan.celesnity.com when a pull request merges. They are written here, not in CI.

- Before pushing a branch that changes code, run the `update-docs` skill (Claude Code plugin `celesnity-docs`:
  `/plugin marketplace add celesnity/celesnity-plane`, then `/plugin install celesnity-docs@celesnity`). It
  updates the pages for the part you changed, or adds a page in the right section for a new part, and adds a
  changelog bullet ending in `(#PR)`.
- Check before pushing: `python3 .github/docs/check_docs.py docs --base origin/main`. CI runs the same check
  and fails when a page whose `sources:` name a changed file did not change.
- A change that does not affect what the docs say (refactor, tests, tooling): label the pull request
  `skip-docs`. To have Claude write the docs in CI instead, label it `docs-write`.
