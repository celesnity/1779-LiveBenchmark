import { expect, test } from '@playwright/test'

const benchmark = '/benchmarks/1779-ie-me-reasoning-benchmark/1.0.0/'

test('redirects the previous leaderboard URL', async ({ page }) => {
  await page.goto('/benchmarks/1779-ie-me/1.0.0/')
  await expect(page).toHaveURL(benchmark)
})

test('opens the release and compares the published results with a keyboard', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('link', { name: 'View leaderboard' }).click()
  await expect(page).toHaveURL(benchmark)
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('1779 IE/ME Reasoning Benchmark')
  const rankings = page.getByRole('table', { name: /Model leaderboard/ })
  const sonnet = rankings.getByRole('row').filter({ hasText: 'Claude Sonnet 5.5' })
  await expect(sonnet).toContainText('249 / 448')
  await expect(sonnet).toContainText('55.6%')
  await expect(sonnet).toContainText('76.6%')
  await expect(sonnet).toContainText('74.5%')
  await expect(sonnet).toContainText('40')
  await expect(rankings.getByRole('row')).toHaveCount(5)
  await expect(page.getByText('Score your own run')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Scoring instructions' })).toBeVisible()

  const median = rankings.getByRole('button', { name: 'Median response time' })
  await median.focus()
  await page.keyboard.press('Enter')
  await expect(rankings.getByRole('row').nth(1)).toContainText('Claude Sonnet 5.5')
  await page.keyboard.press('Enter')
  await expect(rankings.getByRole('row').nth(1)).toContainText('Gemma 4 E4B')

  await page.getByRole('combobox', { name: 'Comparison metric' }).selectOption('judged-parts')
  await expect(page.locator('[data-value="judged-parts"]')).toContainText('76.6%')
  await page.getByRole('combobox', { name: 'Response time percentile' }).selectOption('p95-seconds')
  const point = page.getByRole('button', { name: 'Claude Sonnet 5.5 · 55.6% · 10.5 s' })
  await point.focus()
  await expect(page.locator('.chart-readout:visible')).toContainText('10.5 s')
  await page.getByRole('combobox', { name: 'Topic metric' }).selectOption('parts')
  await expect(page.getByRole('region', { name: 'Topic accuracy by model' })).toContainText('Manual assembly and line balancing')
  await expect(page.getByRole('link', { name: 'Methodology' })).toHaveAttribute('href', '#methodology')
  await expect(page.locator('#methodology')).toBeVisible()
})

test('keeps navigation and controls usable on a phone', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto(benchmark)
  await expect(page.getByRole('link', { name: 'Hugging Face dataset' })).toBeVisible()
  await expect(page.getByRole('combobox', { name: 'Topic metric' })).toBeVisible()
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)
  expect(overflow).toBe(false)
})
