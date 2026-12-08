import data from '../generated/catalog.json'

export type Metric = {
  label: string
  unit: 'percentage' | 'seconds' | 'count'
  direction: 'higher' | 'lower'
}

export type Topic = {
  id: string
  label: string
  items: number
  metrics: Record<string, number>
}

export type Result = {
  id: string
  model: string
  name: string
  provider: string
  items: number
  protocol: string
  origin: 'baseline' | 'submission'
  metrics: Record<string, number>
  topics: Topic[]
  source?: string
  evidence?: { responses: { url: string }; grades: { url: string } }
}

export type Release = {
  id: string
  title: string
  description: string
  version: string
  dataset: string
  license: string
  report: string
  ranking_split: string
  primary_metric: string
  baseline_protocol: string
  active_protocol: string
  ranking_count_metric: string | null
  item_label: string
  topic_note: string | null
  splits: Record<string, { items: number }>
  metrics: Record<string, Metric>
  topic_metrics: Record<string, Metric>
  results: Result[]
  current: boolean
  evaluation_available: boolean
  submission_open: boolean
}

export const catalog = data as Release[]
export const repo = 'https://github.com/celesnity/1779-LiveBenchmark'

export function route(path = '') {
  return `${import.meta.env.BASE_URL.replace(/\/$/, '')}/${path}`
}

// The release a benchmark's own URL shows: the one marked current, else the last listed.
export function latestReleases() {
  const ids = [...new Set(catalog.map(release => release.id))]
  return ids.map(id => {
    const versions = catalog.filter(release => release.id === id)
    return versions.find(release => release.current) ?? versions[versions.length - 1]
  })
}

export function isLatest(release: Release) {
  return latestReleases().some(item => item.id === release.id && item.version === release.version)
}

// Where a release page lives: the newest version at /benchmarks/<id>/, older ones under their version.
export function benchmarkPath(release: Release) {
  return isLatest(release) ? route(`benchmarks/${release.id}/`) : dataPath(release)
}

// Versioned home of a release's files (results.csv, results.json); never moves.
export function dataPath(release: Release) {
  return route(`benchmarks/${release.id}/${release.version}/`)
}

export function format(value: number | undefined, metric: Metric) {
  if (value === undefined) return '—'
  if (metric.unit === 'percentage') return `${value.toFixed(1)}%`
  if (metric.unit === 'seconds') return `${value.toFixed(1)} s`
  return value.toLocaleString('en-US')
}
