// Synthetic negative fixtures are parsed as text only. Never execute them.
import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { validateRenderer } from '../scripts/js-policy.mjs'

const block = [
  'fetch("fixture")', 'new XMLHttpRequest()', 'new WebSocket("fixture")',
  'navigator.sendBeacon("fixture")', 'new EventSource("fixture")',
  'new Worker("fixture")', 'import("fixture")', 'eval("fixture")',
  'Function("fixture")', 'globalThis', 'window', 'self.document',
  'parent.postMessage(0)', 'top.location', 'localStorage.value',
  'document.cookie', 'const d = document', 'node.ownerDocument',
  'const {constructor:x} = node', 'node["con"+"structor"]',
  'node["\\x63onstructor"]', 'node[prop]()', 'const k="constructor"; node[k]',
  'node.innerHTML="fixture"', 'while (1) {}', 'do {} while(x)',
  'for (;;) {}', 'for(let i=0;i<5;--i){}',
  'for(let i=0;i<5;i++){i=0}', 'for(let i=0;i<Infinity;i++){}',
]
assert.equal(block.length,30)
for (const body of block)
  assert.throws(()=>validateRenderer('function render(){'+body+'}'),Error,body)
for (const src of ['function render(', 'function render(){}; run()', 'function render(){} function render(){}',
                   'async function render(){}','function render(){/* </sCript> */}', 'function render(){render()}'])
  assert.throws(()=>validateRenderer(src))
validateRenderer('function render({tables}){ for(let i=0;i<tables.rows.length;i++) { const p=tables.rows[i] } }')
validateRenderer('function render(){/* fetch document */ const label="window" }')
const policy=JSON.parse(readFileSync('engine/renderer-policy.json','utf8'))
for(const name of policy.avoid_identifiers_and_members)
  assert.throws(()=>validateRenderer('function render(){const '+name+'=true}'),Error,name)
for(const method of policy.allowed_document_methods)
  validateRenderer('function render(){document.'+method+'("span")}')
assert.throws(()=>validateRenderer('function render(){document.querySelector("span")}'))
assert.throws(() => validateRenderer([
  'function render({tables}) {',
  '  const items=tables.data',
  '  const a=items[pickIndex()]',
  '  const b=items[flag ? 0 : 1]',
  '  const c=items[n % items.length]',
  '}',
].join('\n')), /plain row index on lines 3, 4, 5.*rows\[i\]/)
validateRenderer('function render({tables}){const a=tables.data; const i=2 % a.length; const item=a[i]}')
const saved = readdirSync('evidence/gallery').filter(n=>n.endsWith('.json'))
assert.equal(saved.length,7)
for (const path of saved) validateRenderer(JSON.parse(readFileSync('evidence/gallery/'+path,'utf8')).code)
console.log('AST policy: 30/30 rejected, 7/7 recorded renderers accepted, syntax/entry guards passed')
