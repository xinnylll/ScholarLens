// Parse untrusted renderers without executing them. This is a conservative guard,
// not a replacement for the browser sandbox, CSP or process timeouts.
import ts from 'typescript'
import { readFileSync } from 'node:fs'

const policy = JSON.parse(readFileSync(new URL('../engine/renderer-policy.json',import.meta.url),'utf8'))
if (!Array.isArray(policy.avoid_identifiers_and_members) || !policy.avoid_identifiers_and_members.length ||
    !Array.isArray(policy.allowed_document_methods) || !policy.allowed_document_methods.length)
  throw Error('Invalid renderer policy')
const forbidden = new Set(policy.avoid_identifiers_and_members)
const K = ts.SyntaxKind
function literal(node) {
  if (ts.isStringLiteralLike(node)) return node.text
  if (ts.isParenthesizedExpression(node)) return literal(node.expression)
  if (ts.isBinaryExpression(node) && node.operatorToken.kind === K.PlusToken) {
    const a = literal(node.left), b = literal(node.right)
    if (a != null && b != null) return a + b
  }
}
function bounded(loop) {
  const {initializer:init,condition:test,incrementor:step} = loop
  if (!init || !test || !step || !ts.isVariableDeclarationList(init) || init.declarations.length !== 1)
    return false
  const decl = init.declarations[0]
  if (!ts.isIdentifier(decl.name) || !decl.initializer || !ts.isBinaryExpression(test)) return false
  const same = n => ts.isIdentifier(n) && n.text === decl.name.text
  if (!same(test.left)) return false
  const up = [K.LessThanToken, K.LessThanEqualsToken].includes(test.operatorToken.kind)
  if (!up && ![K.GreaterThanToken, K.GreaterThanEqualsToken].includes(test.operatorToken.kind)) return false
  if (ts.isIdentifier(test.right) && ['Infinity','NaN',decl.name.text].includes(test.right.text)) return false
  if (ts.isNumericLiteral(test.right) && +test.right.text > 1000000) return false
  // Permit simple counters only. A write to the counter in the body
  // invalidates the termination check, even in a nested function.
  const finite = n => ts.isNumericLiteral(n) && Number.isFinite(Number(n.text)) && Number(n.text) <= 1000000
  const length = n => ts.isPropertyAccessExpression(n) && n.name.text === 'length'
  if (!(finite(test.right) || length(test.right)) ||
      !(finite(decl.initializer) || length(decl.initializer))) return false
  function rewrites(n) {
    if (ts.isBinaryExpression(n) && same(n.left) && n.operatorToken.kind >= K.FirstAssignment &&
        n.operatorToken.kind <= K.LastAssignment) return true
    if ((ts.isPrefixUnaryExpression(n) || ts.isPostfixUnaryExpression(n)) &&
        [K.PlusPlusToken,K.MinusMinusToken].includes(n.operator) && same(n.operand)) return true
    return !!ts.forEachChild(n, rewrites)
  }
  if (rewrites(loop.statement)) return false
  if ((ts.isPrefixUnaryExpression(step) || ts.isPostfixUnaryExpression(step)) && same(step.operand)) {
    return step.operator === (up ? K.PlusPlusToken : K.MinusMinusToken)
  }
  return ts.isBinaryExpression(step) && same(step.left) && ts.isNumericLiteral(step.right) &&
    +step.right.text > 0 && step.operatorToken.kind === (up ? K.PlusEqualsToken : K.MinusEqualsToken)
}
export function validateRenderer(code, aliases=[]) {
  if (typeof code !== 'string' || code.length > 40000 ||
      code.toLowerCase().includes('</script') || code.toLowerCase().includes('<script'))
    throw Error('Invalid inline script boundary or size')
  const file = ts.createSourceFile('figure.js', code, ts.ScriptTarget.ES2022, true, ts.ScriptKind.JS)
  if (file.parseDiagnostics.length) throw Error('Invalid JavaScript syntax')
  const [entry] = file.statements
  if (file.statements.length !== 1 || !ts.isFunctionDeclaration(entry) || entry.name?.text !== 'render' ||
      entry.modifiers?.length || entry.asteriskToken || !entry.body)
    throw Error('Expected one synchronous function render')
  const constantKeys = new Map()
  function constants(node) {
    if (ts.isVariableDeclaration(node) && ts.isIdentifier(node.name) && node.initializer) {
      const value = literal(node.initializer)
      if (value != null && forbidden.has(value)) constantKeys.set(node.name.text,value)
    }
    ts.forEachChild(node,constants)
  }
  constants(file)
  // Report direct uses of destructured host libraries, including renamed inputs.
  // This metadata is advisory. A shadowed name may refer to a different object.
  const bindings = new Map(), references = new Map()
  const inputs = entry.parameters[0]?.name
  if (inputs && ts.isObjectBindingPattern(inputs)) {
    for (const item of inputs.elements) {
      const key = (item.propertyName ?? item.name).text
      if (aliases.includes(key) && ts.isIdentifier(item.name)) bindings.set(item.name.text, key)
    }
  }
  const indexLines = new Set()
  function visit(node) {
    function reject(message) {
      const {line} = file.getLineAndCharacterOfPosition(node.getStart(file))
      throw Error(message + ' on line ' + (line + 1))
    }
    if ([K.ImportKeyword,K.ImportDeclaration,K.MetaProperty,K.DebuggerStatement,K.WithStatement,
         K.WhileStatement,K.DoStatement,K.ForInStatement,K.JsxElement,K.JsxSelfClosingElement].includes(node.kind))
      reject('Unsupported statement or dynamic loading')
    if (ts.isForStatement(node) && !bounded(node)) reject('Use a bounded counter loop')
    if (ts.isIdentifier(node)) {
      const name = node.text, p = node.parent
      if (bindings.has(name) && p.expression === node &&
          (ts.isPropertyAccessExpression(p) || ts.isElementAccessExpression(p) ||
           ts.isCallExpression(p) || ts.isNewExpression(p))) {
        const key = bindings.get(name)
        if (!references.has(key)) references.set(key, new Set())
        const sites = references.get(key)
        if (sites.size < 6) sites.add(file.getLineAndCharacterOfPosition(node.getStart(file)).line + 1)
      }
      const localProperty = (name === 'top' || name === 'parent') &&
        (ts.isPropertyAccessExpression(p) || ts.isPropertyAssignment(p)) && p.name === node
      if (forbidden.has(name) && !localProperty) reject('Unsupported capability ' + name)
      if (name === 'document' && !(ts.isPropertyAccessExpression(p) && p.expression === node &&
          policy.allowed_document_methods.includes(p.name.text)))
        reject('Use only local element creation')
      if (name === 'render' && p !== entry) reject('Recursive render reference')
    }
    if (ts.isElementAccessExpression(node) || ts.isComputedPropertyName(node)) {
      const key = ts.isElementAccessExpression(node) ? node.argumentExpression : node.expression
      const value = literal(key) ?? (ts.isIdentifier(key) ? constantKeys.get(key.text) : undefined)
      if (value != null) {
        if (forbidden.has(value) || value === 'document') reject('Unsupported computed member')
      } else {
        if (ts.isComputedPropertyName(node) || ts.isCallExpression(node.parent) && node.parent.expression === node)
          reject('Dynamic method calls are not available')
        if (!(ts.isIdentifier(key) || ts.isNumericLiteral(key) || ts.isPropertyAccessExpression(key) ||
             ts.isBinaryExpression(key) && [K.MinusToken,K.PercentToken,K.PlusToken].includes(key.operatorToken.kind)
             && ts.isNumericLiteral(key.right))) {
          indexLines.add(file.getLineAndCharacterOfPosition(node.getStart(file)).line + 1)
        }
      }
    }
    if (ts.isBindingElement(node) && node.propertyName && ts.isStringLiteral(node.propertyName) &&
        forbidden.has(node.propertyName.text)) reject('Unsupported binding')
    if (ts.isCallExpression(node) && ts.isPropertyAccessExpression(node.expression) &&
        ['html','write','writeln'].includes(node.expression.name.text)) reject('Use plain text')
    ts.forEachChild(node, visit)
  }
  visit(file)
  if (indexLines.size) {
    const lines = [...indexLines].slice(0, 10).join(', ')
    throw Error('Use a plain row index on lines ' + lines +
      '. Use rows[i] with a simple integer variable. No nested arithmetic, calls or conditionals inside []. Check all subscripts.')
  }
  return Object.fromEntries([...references].map(([name, sites]) => [name, [...sites]]))
}

if (process.argv[2] === '--check') {
  try {
    const describe = process.argv[3] === '--references'
    const registry = describe ? JSON.parse(readFileSync(
      new URL('../engine/vis/libraries/registry.yaml',import.meta.url),'utf8')) : {}
    const references = validateRenderer(readFileSync(0,'utf8'), Object.values(registry).map(s=>s.alias))
    process.stdout.write(describe ? JSON.stringify({status:'OK',references}) : 'OK')
  } catch (e) {
    process.stdout.write(String(e.message).slice(0,180))
    process.exitCode = 1
  }
}
