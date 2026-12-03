import { defineConfig } from 'astro/config'

const base = process.env.SITE_BASE ?? '/'

export default defineConfig({
  site: process.env.SITE_URL ?? 'https://celesnity.github.io',
  base,
  trailingSlash: 'always',
  redirects: {
    '/benchmarks/1779-ie-me/1.0.0': `${base.replace(/\/$/, '')}/benchmarks/1779-ie-me-reasoning-benchmark/1.0.0/`,
  },
})
