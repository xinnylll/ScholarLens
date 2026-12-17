import { mkdirSync, copyFileSync } from 'node:fs'
mkdirSync('.local/lib', { recursive: true })
for (const [name, from] of Object.entries({
  d3: 'd3/dist/d3.min.js',
  plot: '@observablehq/plot/dist/plot.umd.min.js',
}))
  copyFileSync('node_modules/' + from, '.local/lib/' + name + '.js')
