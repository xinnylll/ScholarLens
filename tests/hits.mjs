import { session, ready, selectExample, point, shot } from './ui.mjs'
await session(async (p) => {
  for (let i of [1, 2]) {
    const f = await selectExample(p, i)
    await shot(p, 'actual' + i)
    for (let n = 0; n < 6; n++)
      console.log(i, n, await point(f, '[data-mark="coauthor_links:' + n + '"]'))
  }
}, 18781)
