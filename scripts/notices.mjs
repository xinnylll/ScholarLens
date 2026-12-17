import { existsSync, readFileSync, readdirSync, writeFileSync } from 'node:fs'
const lock = JSON.parse(readFileSync('package-lock.json')).packages
let content =
  '# Third-party notices\n\nOpenAlex metadata is distributed under CC0. See data/snapshot.json for retrieval details. Python Requests uses Apache-2.0. Its dependencies are installed separately. The following texts are from locally installed packages, including D3 modules and distribution dependencies. This file does not grant rights to any third-party content.\n'
for (const [path, entry] of Object.entries(lock)) {
  if (!path || !existsSync(path)) continue
  const name = path.replace('node_modules/', '')
  const license = readdirSync(path).find((n) => /^licen[sc]e(\.md|\.txt)?$/i.test(n))
  content +=
    '\n## ' + name + ' ' + entry.version + ' · ' + (entry.license || 'see package') + '\n\n'
  if (license) content += readFileSync(path + '/' + license, 'utf8').trim() + '\n'
}
writeFileSync('docs/third-party.md', content)
