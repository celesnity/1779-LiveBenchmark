import type { Release } from './catalog'
import { repo } from './catalog'
import { rankedRows } from './stats'

export function runCommands(release: Release) {
  const id = release.id
  const v = release.version
  return {
    setup: 'uv sync --locked --no-dev',
    dry: `uv run --locked --no-dev livebench run ${id} --version ${v} --split dev \\\n  --backend ollama --model qwen3:8b --out runs/quickstart --dry-run`,
    full: `uv run --locked --no-dev livebench run ${id} --version ${v} \\\n  --backend openai --model YOUR_MODEL --workers 4 \\\n  --reasoning-effort medium --max-output-tokens 32000 --out runs/my-model`,
    score: `uv run --locked --no-dev livebench eval --run-dir runs/my-model --numeric-only`,
  }
}

export function citation(release: Release) {
  const key = release.id.replace(/[^a-z0-9]/gi, '').slice(0, 24)
  return `@misc{${key}_${release.version.replace(/\./g, '_')},
  title        = {${release.title}},
  author       = {{1779 Lab, Celesnity}},
  howpublished = {\\url{https://huggingface.co/datasets/${release.dataset}}},
  note         = {Version ${release.version}, ${release.license}. Code: ${repo}}
}`
}

/** CSV of the ranked results for the active protocol. */
export function resultsCsv(release: Release) {
  const rows = rankedRows(release, release.active_protocol)
  const keys = Object.keys(release.metrics)
  const header = ['rank', 'model', 'name', 'provider', 'origin', 'protocol', 'items', ...keys, 'ci95_low', 'ci95_high']
  const escape = (value: unknown) => {
    const text = value === undefined || value === null ? '' : String(value)
    return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text
  }
  const lines = rows.map(row => [row.rank, row.model, row.name, row.provider, row.origin, row.protocol, row.items,
    ...keys.map(key => key === release.primary_metric ? row.score.toFixed(2) : row.metrics[key]),
    row.interval?.[0].toFixed(2), row.interval?.[1].toFixed(2)].map(escape).join(','))
  return [header.join(','), ...lines].join('\n') + '\n'
}
