import type { APIRoute } from 'astro'
import { catalog, type Release } from '../../../../lib/catalog'
import { rankedRows } from '../../../../lib/stats'

export function getStaticPaths() {
  return catalog.map(release => ({ params: { benchmark: release.id, version: release.version }, props: { release } }))
}

export const GET: APIRoute = ({ props }) => {
  const release = (props as { release: Release }).release
  const { results, ...meta } = release
  const ranked = rankedRows(release, release.active_protocol).map(({ score, interval, ...row }) => ({
    ...row, score, ci95: interval ?? null,
  }))
  return new Response(JSON.stringify({ ...meta, results: ranked }, null, 2), { headers: { 'Content-Type': 'application/json' } })
}
