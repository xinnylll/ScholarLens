import { chromium } from 'playwright'
import { pathToFileURL } from 'node:url'
import { readFileSync, readdirSync } from 'node:fs'
import assert from 'node:assert/strict'
const b = await chromium.launch({ channel: process.env.SL_BROWSER || 'chrome' })
try {
  const p = await b.newPage({ offline: true, viewport: { width: 1440, height: 900 } })
  for (const file of readdirSync('docs/interactive').filter((n) => n.endsWith('.html'))) {
    await p.goto(pathToFileURL('docs/interactive/' + file).href)
    const f = p.frames()[1]
    const data = JSON.parse(readFileSync('evidence/gallery/' + file.replace('.html', '.json')))
    await f.locator('[data-mark]').first().waitFor({ timeout: 5000 })
    assert.equal(await f.locator('[data-mark]').count(), data.checks.marks)
    if (file === 'matrix.html') {
      const cells = await f.evaluate(() =>
        [...document.querySelectorAll('[data-mark]')].map((e) => [
          e.dataset.mark,
          +e.getAttribute('x'),
          +e.getAttribute('y'),
        ]),
      )
      const people = data.tables.top_authors.toSorted((a, b) =>
        a.primary_institution < b.primary_institution
          ? -1
          : a.primary_institution > b.primary_institution
            ? 1
            : a.author_name.localeCompare(b.author_name),
      )
      const unit = Math.min(...cells.flatMap((c) => c.slice(1)).filter((x) => x > 0))
      for (const [i, e] of data.tables.coauthor_links.entries()) {
        const a = people.findIndex((x) => x.author_id === e.source_id),
          b = people.findIndex((x) => x.author_id === e.target_id)
        const pair = cells
          .filter((c) => c[0] === 'coauthor_links:' + i)
          .map((c) => c.slice(1).map((z) => Math.round(z / unit)))
        assert.deepEqual(
          pair.sort(),
          [
            [a, b],
            [b, a],
          ].sort(),
        )
      }
      await f.locator('[data-mark]').first().click()
      assert.equal(await f.locator('.sl-selected').count(), 2)
      console.log(
        'Verified matrix symmetry, sorted coordinates, and dual cell selection for one link.',
      )
    } else {
      await f.locator('[data-mark]').first().press('Enter')
      assert((await f.locator('.sl-selected').count()) > 0)
    }
    console.log(file, data.checks.marks, 'marks, offline selection passed')
  }
} finally {
  await b.close()
}
