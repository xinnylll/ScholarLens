import { session, selectExample, shot } from './ui.mjs'
await session(async (p) => {
  const n = await p.locator('.example').count()
  for (let i = 0; i < n; i++) {
    const f = await selectExample(p, i)
    await p.waitForTimeout(i === 1 ? 4000 : 300)
    await shot(p, 'study' + i)
    console.log(
      i,
      await f.evaluate(() => [
        document.querySelectorAll('[data-mark]').length,
        document.querySelector('input')?.outerHTML,
        document.querySelector('[data-mark]')?.outerHTML.slice(0, 200),
      ]),
    )
  }
}, 18770)
