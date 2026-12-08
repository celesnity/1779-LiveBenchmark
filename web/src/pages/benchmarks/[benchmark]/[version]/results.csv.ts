import type { APIRoute } from 'astro'
import { catalog, type Release } from '../../../../lib/catalog'
import { resultsCsv } from '../../../../lib/commands'

export function getStaticPaths() {
  return catalog.map(release => ({ params: { benchmark: release.id, version: release.version }, props: { release } }))
}

export const GET: APIRoute = ({ props }) =>
  new Response(resultsCsv((props as { release: Release }).release), { headers: { 'Content-Type': 'text/csv; charset=utf-8' } })
