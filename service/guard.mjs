// Only opaque, temporary access and replay state is durable. No user content or IPs.
const bytes = new TextEncoder()
const hex = buffer => Array.from(new Uint8Array(buffer), n => n.toString(16).padStart(2, '0')).join('')

export class Failure extends Error {
  constructor(status, code) { super(code); this.status = status }
}
export function requireThat(ok, status = 400, code = 'invalid') {
  if (!ok) throw new Failure(status, code)
}
async function sign(env, scope, value) {
  const key = await crypto.subtle.importKey('raw', bytes.encode(env.FILE_SIGNING_KEY),
    {name: 'HMAC', hash: 'SHA-256'}, false, ['sign'])
  return hex(await crypto.subtle.sign('HMAC', key, bytes.encode(scope + ':' + value)))
}
function equalDigest(left, right) {
  let mismatch = 0
  for (let i = 0; i < 64; ++i) mismatch |= left.charCodeAt(i) ^ right.charCodeAt(i)
  return mismatch === 0
}
export async function login(request, env, pass, now) {
  const db = env.DB
  const window = 600_000
  const bucket = await sign(env, String(Math.floor(now / window)), request.headers.get('CF-Connecting-IP') ?? 'visitor')
  await db.batch(['file_turns', 'file_sessions', 'login_windows'].map(name =>
    db.prepare('DELETE FROM ' + name + ' WHERE expires <= ?').bind(now)))
  const attempt = await db.prepare(`INSERT INTO login_windows(bucket, attempts, expires) VALUES(?,1,?)
    ON CONFLICT(bucket) DO UPDATE SET attempts=attempts+1 WHERE attempts<12 RETURNING attempts`)
    .bind(bucket, now + window).first()
  requireThat(attempt, 429, 'slow_down')
  const [actual, expected] = await Promise.all([pass, env.FILE_ACCESS_CODE].map(s => sign(env, 'code', s)))
  requireThat(equalDigest(actual, expected), 401, 'wrong_code')
  const token = hex(crypto.getRandomValues(new Uint8Array(32)))
  const expires = now + 2 * 3600_000
  const owner = await sign(env, 'session', token)
  await db.batch([
    db.prepare('DELETE FROM login_windows WHERE bucket=?').bind(bucket),
    db.prepare('INSERT INTO file_sessions(owner,expires) VALUES(?,?)').bind(owner, expires),
  ])
  return {token, expires}
}
export async function authorize(request, env, now) {
  const token = request.headers.get('X-ScholarLens-Session')
  requireThat(token && /^[a-f0-9]{64}$/.test(token), 401, 'expired')
  const owner = await sign(env, 'session', token)
  const session = await env.DB.prepare('SELECT expires FROM file_sessions WHERE owner=? AND expires>?')
    .bind(owner, now).first()
  requireThat(session, 401, 'expired')
  return {owner, expires: session.expires}
}
export async function logout(env, owner) {
  await env.DB.batch([
    env.DB.prepare('DELETE FROM file_sessions WHERE owner=?').bind(owner),
    env.DB.prepare('DELETE FROM file_turns WHERE owner=?').bind(owner),
  ])
}

// D1 serializes each write. Check and consume the previous stage in ONE statement.
// A failed/abandoned upstream request never restores a reusable continuation.
export async function reserve(env, session, data, now) {
  const {owner, expires} = session
  const {job, step, context} = data
  const lease = now + 110_000
  const db = env.DB
  const ready = `EXISTS(SELECT 1 FROM file_sessions WHERE owner=? AND expires>?)
    AND NOT EXISTS(SELECT 1 FROM file_turns WHERE owner=? AND lease>?)
    AND (SELECT COUNT(*) FROM file_turns WHERE lease>?) < 4`
  const args = [owner, now, owner, now, now]
  let row
  if (step === 0) {
    row = await db.prepare(`INSERT OR IGNORE INTO file_turns(id,owner,stage,lease,expires)
      SELECT ?,?,0,?,? WHERE ${ready} RETURNING stage`)
      .bind(job, owner, lease, expires, ...args).first()
  } else {
    const proof = await sign(env, job, JSON.stringify(context))
    row = await db.prepare(`UPDATE file_turns SET proof=NULL,lease=?
      WHERE id=? AND owner=? AND stage=? AND proof=? AND expires>? AND ${ready} RETURNING stage`)
      .bind(lease, job, owner, step, proof, now, ...args).first()
  }
  requireThat(row, 409, 'busy_or_replayed')
}
export async function complete(env, owner, {job,step}, next) {
  const proof = next && step < 3 ? await sign(env, job, JSON.stringify(next)) : null
  const row = await env.DB.prepare(`UPDATE file_turns SET stage=?, proof=?, lease=0
    WHERE id=? AND owner=? AND stage=? AND proof IS NULL RETURNING stage`)
    .bind(proof ? step+1 : 4, proof, job, owner, step).first()
  requireThat(row, 401, 'expired')
}
