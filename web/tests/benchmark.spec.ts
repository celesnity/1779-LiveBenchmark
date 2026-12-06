import { expect, test } from '@playwright/test'

const benchmark = '/benchmarks/1779-ie-me-reasoning-benchmark/'

test('redirects the previous leaderboard URLs', async ({ page }) => {
  await page.goto('/benchmarks/1779-ie-me/1.0.0/')
  await expect(page).toHaveURL(benchmark)
  await page.goto('/benchmarks/1779-ie-me-reasoning-benchmark/1.0.0/')
  await expect(page).toHaveURL(benchmark)
})

test('opens the release and reads the results matrix', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('link', { name: 'View leaderboard' }).click()
  await expect(page).toHaveURL(benchmark)
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('1779 IE/ME Reasoning Benchmark')

  const matrix = page.getByRole('table', { name: /Model leaderboard/ })
  await expect(matrix.locator('tbody tr')).toHaveCount(4)
  await expect(matrix.getByRole('columnheader', { name: 'By topic · numeric check' })).toBeVisible()
  const sonnet = matrix.getByRole('row').filter({ hasText: 'Claude Sonnet 5.5' })
  await expect(sonnet).toContainText('249 / 448')
  await expect(sonnet).toContainText('55.6%')
  await expect(sonnet).toContainText('95% CI 51.0–60.1')
  await expect(sonnet).toContainText('76.6%')
  await expect(matrix.getByRole('columnheader', { name: /line balancing, 100 questions/i })).toBeVisible()
  await expect(page.getByText('Score your own run.')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Scoring instructions' })).toBeVisible()
})

test('sorts by metrics and topics with a keyboard', async ({ page }) => {
  await page.goto(benchmark)
  const matrix = page.getByRole('table', { name: /Model leaderboard/ })
  const firstRow = matrix.locator('tbody tr').first()

  const median = matrix.getByRole('button', { name: 'Median response time' })
  await median.focus()
  await page.keyboard.press('Enter')
  await expect(firstRow).toContainText('Claude Sonnet 5.5')
  await page.keyboard.press('Enter')
  await expect(firstRow).toContainText('Gemma 4 E4B')
  await expect(page).toHaveURL(/sort=median-seconds/)

  const control = matrix.getByRole('button', { name: /Control systems for industry, 4 questions/ })
  await control.focus()
  await expect(page.locator('output.readout')).toContainText('Control systems')
  await page.keyboard.press('Enter')
  await expect(firstRow).toContainText('Claude Haiku 5.5')
  await expect(page).toHaveURL(/sort=topic-/)
})

test('switches topic metric and shows every metric', async ({ page }) => {
  await page.goto(benchmark)
  const matrix = page.getByRole('table', { name: /Model leaderboard/ })
  await expect(matrix.getByRole('button', { name: 'P95 response time' })).toBeHidden()
  await page.getByRole('checkbox', { name: 'All metrics' }).check({ force: true })
  await expect(matrix.getByRole('button', { name: 'P95 response time' })).toBeVisible()
  await expect(matrix.getByRole('row').filter({ hasText: 'Claude Sonnet 5.5' })).toContainText('74.5%')

  const firstCell = matrix.getByRole('row').filter({ hasText: 'Claude Sonnet 5.5' }).locator('td.cell').first()
  await expect(firstCell).toContainText('47')
  await page.getByRole('radiogroup', { name: 'Topic cells' }).getByRole('radio', { name: 'Answer parts' }).check({ force: true })
  await expect(firstCell).toContainText('78')
})

test('redraws the charts from their controls', async ({ page }) => {
  await page.goto(benchmark)
  await expect(page.locator('viz-panel[data-chart="gap"] h3')).toHaveText(/Every model gets parts right more often than whole questions: 21 to 34 points more/)
  const rank = page.locator('viz-panel[data-chart="rank"]')
  await expect(rank.locator('svg')).toHaveAttribute('aria-label', /^Whole-question accuracy, highest first: Claude Sonnet 5.5 55.6%/)
  await rank.getByRole('radio', { name: 'Trap follows' }).check({ force: true })
  await expect(rank.locator('svg')).toHaveAttribute('aria-label', /^Trap follows, lowest first: Claude Sonnet 5.5 40; Claude Haiku 5.5 57/)

  const speed = page.locator('viz-panel[data-chart="frontier"]')
  await speed.getByRole('radio', { name: 'P95' }).check({ force: true })
  await expect(speed.locator('svg')).toHaveAttribute('aria-label', /Claude Sonnet 5.5 55.6% at 10.5 s/)
  await expect(speed.locator('svg')).toContainText('log scale')
  await speed.getByRole('checkbox', { name: 'Log scale' }).uncheck({ force: true })
  await expect(speed.locator('svg')).not.toContainText('log scale')

  const point = speed.locator('.mark').filter({ hasText: 'GPT-6 Luna' })
  await point.focus()
  await expect(speed.locator('.viz-tip')).toBeVisible()
  await expect(speed.locator('.viz-tip')).toContainText('26.8%')

  await expect(page.locator('.more-views')).toHaveCount(0)
  await expect(page.locator('viz-panel[data-chart="latency"]')).toBeVisible()

  const h2h = page.getByRole('table', { name: /Pairwise differences/ })
  await expect(h2h.getByRole('row').filter({ hasText: /^Claude Sonnet 5.5/ })).toContainText('+22.3')
})

test('reads method and downloads', async ({ page }) => {
  await page.goto(benchmark)
  await expect(page.locator('.method-toc').getByRole('link', { name: 'Methodology' })).toHaveAttribute('href', '#methodology')
  await expect(page.getByRole('link', { name: 'Hugging Face dataset' }).first()).toHaveAttribute('target', '_blank')
  await expect(page.locator('#methodology')).toBeVisible()
  // Result files keep their versioned URL while the page moves with the newest release.
  await expect(page.getByRole('link', { name: 'Download CSV' })).toHaveAttribute('href', benchmark + '1.0.0/results.csv')
  const csv = await page.request.get(benchmark + '1.0.0/results.csv')
  expect(await csv.text()).toContain('Claude Sonnet 5.5')
  const json = await (await page.request.get(benchmark + '1.0.0/results.json')).json()
  expect(json.results[0].ci95[0]).toBeCloseTo(51.0, 0)
})

test('keeps navigation and controls usable on a phone', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto(benchmark)
  await expect(page.getByRole('link', { name: 'Hugging Face dataset' })).toBeVisible()
  await expect(page.getByRole('radiogroup', { name: 'Topic cells' })).toBeVisible()
  await expect(page.getByRole('table', { name: /Model leaderboard/ }).getByRole('rowheader', { name: /Claude Sonnet 5.5/ })).toBeVisible()
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)
  expect(overflow).toBe(false)
})

test('reads the area atlas and opens a topic in the matrix', async ({ page }) => {
  await page.goto(benchmark)
  const atlas = page.locator('area-atlas')
  const sheets = atlas.locator('.sheet')
  await expect(sheets).toHaveCount(6)
  const handling = sheets.filter({ hasText: 'Material handling' })
  await expect(handling).toContainText('Weakest area for 3 of 4 models')
  await expect(sheets.filter({ hasText: 'Planning and scheduling' })).toContainText('Tied lead')

  await atlas.locator('select[name="atlas-focus"]').selectOption({ label: 'GPT-6 Luna' })
  await expect(sheets.first().locator('.sheet-body:not([hidden]) .strip:not([hidden])')).toHaveAttribute('data-model', 'gpt-6-luna')
  await expect(handling.locator('.sheet-body:not([hidden]) .strip:not([hidden])')).toHaveAttribute('data-model', 'gpt-6-luna')

  await atlas.locator('select[name="atlas-order"]').selectOption('size')
  await expect(sheets.first()).toContainText('Manufacturing systems')

  await atlas.getByRole('radio', { name: 'Answer parts' }).check({ force: true })
  await expect(sheets.first().locator('.sheet-body:not([hidden])')).toHaveAttribute('data-metric', 'parts')

  await sheets.first().locator('.sheet-body:not([hidden]) .strip:not([hidden]) a').first().click()
  await expect(page).toHaveURL(/sort=topic-14/)
  const matrix = page.getByRole('table', { name: /Model leaderboard/ })
  await expect(matrix.locator('thead th[aria-sort]')).toHaveCount(1)
})
