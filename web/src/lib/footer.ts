import { benchmarkPath, latestReleases, repo, route } from './catalog'

// Everything the footer says, in one place. Edit the words and links here;
// Footer.astro only lays them out. External links get a ↗ and open in a new tab.

export type FooterLink = { label: string; href: string }
export type FooterColumn = FooterLink & { links: FooterLink[] }

export const footerIntro = 'Public benchmarks and leaderboards from 1779 Lab, Celesnity’s research laboratory.'

export const footerContact: FooterLink[] = [
  { label: 'start@celesnity.com', href: 'mailto:start@celesnity.com' },
  { label: 'GitHub', href: repo },
]


export const footerColumns: FooterColumn[] = [
  {
    label: 'Benchmarks',
    href: route('#benchmarks'),
    links: [
      ...latestReleases().map(release => ({ label: release.title.replace(/^1779 /, ''), href: benchmarkPath(release) })),
      { label: 'Datasets on Hugging Face', href: 'https://huggingface.co/1779-lab' },
    ],
  },
  {
    label: 'Run and contribute',
    href: repo,
    links: [
      { label: 'Quickstart', href: repo + '#quickstart' },
      { label: 'Contributing', href: repo + '/blob/main/CONTRIBUTING.md' },
      { label: 'Source code', href: repo },
    ],
  },
  {
    label: '1779 Lab',
    href: 'https://celesnity.com/1779',
    links: [
      { label: 'Newcomen', href: 'https://celesnity.com/newcomen' },
      { label: 'Blog', href: 'https://celesnity.com/blog' },
      { label: 'Docs', href: 'https://docs.celesnity.com/' },
      { label: 'Celesnity', href: 'https://celesnity.com' },
    ],
  },
]

export const footerPolicies: FooterLink[] = [
  { label: 'Privacy Notice', href: 'https://celesnity.com/policies/privacy-notice' },
  { label: 'Cookie Notice', href: 'https://celesnity.com/policies/cookie-notice' },
  { label: 'Website Terms of Use', href: 'https://celesnity.com/policies/terms-of-use' },
  { label: 'Security', href: 'https://celesnity.com/policies/security' },
]

export const footerLicence = 'Code Apache-2.0 · Datasets CC BY 4.0'
export const footerLegal = ['© 2026 Celesnity Ltd.', 'All Rights Reserved.']
export const footerPlace = { label: 'London, UK', timeZone: 'Europe/London' }

export const footerSocials = [
  { name: 'X', href: 'https://x.com/celesnity', path: 'M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z' },
  { name: 'LinkedIn', href: 'https://www.linkedin.com/company/celesnity/', path: 'M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 1 1 0-4.125 2.062 2.062 0 0 1 0 4.125zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.225 0z' },
]
