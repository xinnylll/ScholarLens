import {requireThat} from './guard.mjs'

export const roles = ['planner','analyst','visualization','reviewer']
const count = (n, lo=0, hi=50000) => Number.isSafeInteger(n) && lo <= n && n <= hi
const string = (x, length=500) => typeof x === 'string' && x.trim() && x.length <= length &&
  !/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/.test(x)
const list = (a, max, test, min=1) => Array.isArray(a) && a.length >= min && a.length <= max && a.every(test)
const distinct = a => a.length === new Set(a).size
export function keys(x, names) {
  return !!x && typeof x === 'object' && !Array.isArray(x) &&
    Object.keys(x).length === names.length && names.every(k => Object.hasOwn(x, k))
}
function safeField(f, i, n) {
  return keys(f, ['index','name','kind','unit','valid','missing','distinct','invalid']) &&
    f.index === i && string(f.name, 240) && ['number','text','date','category','identifier','empty'].includes(f.kind) &&
    ['', '$','%','¥','£','€'].includes(f.unit) && count(f.valid) && count(f.missing) && count(f.invalid) &&
    f.valid+f.missing+f.invalid === n && count(f.distinct, f.valid ? 1 : 0, f.valid)
}
const opt = (value, options) => options?.length ? options.includes(value) : value === null
const bindingKeys = ['x','y','z','stat','focus','period']
function binding(b, fields, method, prior=false) {
  if (!method || !opt(b.stat, method.stats) || !opt(b.period, method.periods) || !opt(b.focus, method.focus)) return false
  const indexes = [b.x,b.y,b.z]
  return distinct(indexes.filter(i => i !== null)) && indexes.every((index, i) => {
    const need = method.roles[i]?.[1]
    if (!need) return index === null
    if (index === null) return need.endsWith('?') && (!method.periods || b.stat === 'count')
    if (!count(index,0,fields.length-1) || (i === 1 && method.periods && b.stat === 'count')) return false
    const field = fields[index], kind = need.replace(/\?$/, '')
    return prior || (field.valid > 0 && (kind === 'label' || kind === field.kind) &&
      (kind !== 'category' || field.distinct <= 8) && !(kind === 'number' && field.unit === '%' && b.stat === 'sum'))
  })
}
function safeStart(ctx, methods) {
  if (!keys(ctx,['question','profile']) || !string(ctx.question,600)) return false
  const p = ctx.profile
  if (!keys(p,['size','scope','fields','available','previous']) || !count(p.size,1) ||
      !['all','current','selected'].includes(p.scope) ||
      !list(p.fields,80,(f,i) => safeField(f,i,p.size)) ||
      !list(p.available,32,k => typeof k === 'string' && Object.hasOwn(methods,k)) || !distinct(p.available)) return false
  const b = p.previous
  return b === null || keys(b,['method', ...bindingKeys]) && typeof b.method === 'string' &&
    Object.hasOwn(methods,b.method) && binding(b,p.fields,methods[b.method],true)
}
function measurements(m, n, designs, method) {
  if (!keys(m,['used','excluded','tables','views','selectable']) || !count(m.used,1) ||
      !count(m.excluded) || m.used + m.excluded !== n ||
      !list(m.views,16,v => typeof v === 'string' && Object.hasOwn(designs,v)) || !distinct(m.views)) return false
  const first = designs[m.views[0]]
  return method?.outputs.includes(first.accepts) && keys(m.tables,first.marks.map(x => x.table)) && Object.values(m.tables).every(x => count(x,1)) &&
    m.views.every(id => designs[id].accepts === first.accepts) &&
    list(m.selectable,32,s => typeof s === 'string' && Object.hasOwn(first.fields,s),0) && distinct(m.selectable)
}
function checks(values, marks) {
  const sizes = [[900,560],[390,844],[1440,900]]
  return list(values,3,(v,i) => keys(v,['width','height','marks','covered','tooltip','keyboard','click']) &&
    v.width === sizes[i][0] && v.height === sizes[i][1] && v.marks === marks &&
    v.covered === marks && v.tooltip === true && v.keyboard === true && v.click === true,3)
}

export function validateStep(data, catalog) {
  requireThat(keys(data,['job','step','context','report']) && typeof data.job === 'string' &&
    /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(data.job) && count(data.step,0,3))
  const {context:c,step,report} = data
  // At steps 1..3 the entire prior context must also match a one-use HMAC in D1.
  if (!step) requireThat(safeStart(c,catalog.methods))
  else requireThat(c?.profile && c.planner && (step < 2 || c.analyst) &&
    (step < 3 || c.visualization && c.measurements?.tables))
  if (step < 2) requireThat(report === null)
  if (step === 2) requireThat(measurements(report,c.profile.size,catalog.designs,catalog.methods[c.planner.method]))
  if (step === 3) requireThat(checks(report,Object.values(c.measurements.tables).reduce((a,b) => a+b,0)))
}
export function prepare(data, catalog) {
  const {step,report} = data, context = {...data.context}
  const extra = {}
  if (step === 0) {
    extra.methods = Object.fromEntries(context.profile.available.map(k => [k,catalog.methods[k]]))
  } else {
    extra.method = catalog.methods[context.planner.method]
    if (step === 2) context.measurements = report
    if (step === 3) context.checks = report
    if (step >= 2) extra.designs = Object.fromEntries(context.measurements.views.map(k => [k,catalog.designs[k]]))
  }
  return {context, payload: {...context,...extra}}
}

export function approveOutput(out, role, ctx, catalog) {
  const valid = ok => requireThat(ok,502,'unusable')
  if (keys(out,['decline']) && string(out.decline)) return false
  if (role === 'planner') {
    valid(keys(out,['method','goal','reason','alternative']) && ctx.profile.available.includes(out.method) &&
      string(out.goal) && string(out.alternative) && string(out.reason))
  } else if (role === 'analyst') {
    valid(keys(out,[...bindingKeys,'reason']) && string(out.reason) &&
      binding(out,ctx.profile.fields,catalog.methods[ctx.planner.method]))
  } else if (role === 'visualization') {
    const s = out?.spotlight, fields = ctx.measurements.selectable
    valid(keys(out,['view','accent','spotlight','reason']) && string(out.reason) &&
      ctx.measurements.views.includes(out.view) && ['teal','blue','plum'].includes(out.accent) &&
      (fields.length ? keys(s,['field','order','count']) && fields.includes(s.field) &&
        ['high','low'].includes(s.order) && count(s.count,1,5) : s === null))
  } else {
    valid(keys(out,['approved','reason']) && typeof out.approved === 'boolean' && string(out.reason))
  }
  return true
}
