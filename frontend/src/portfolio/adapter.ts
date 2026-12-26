import type { AxiosAdapter } from 'axios'
import type { Detail, Info, Metrics, Evaluation, Review } from '../types'
import snapshot from '../../demo/portfolio.json?url'

type Fixture = {
  cases: Detail[]
  reserve: Detail[]
  info: Info
  benchmark: Evaluation['data'] & { run: string; size: number }
}
const waiting = 'AWAITING_REVIEW'
const today = (time: string) => time.slice(0, 10)

// The sample window ends on the export date, independently of the visitor's local clock.
function totals(rows: Detail[], days: number) {
  const end = rows
    .map((r) => today(r.created))
    .sort()
    .at(-1)!
  const activity = Array.from({ length: days }, (_, i) => ({
    date: new Date(Date.parse(end) - (days - i - 1) * 86400000).toISOString().slice(0, 10),
    cases: 0,
    high: 0,
    pending: 0,
    fraud: 0,
  }))
  const stats: Metrics = {
    total: 0,
    pending: 0,
    high: 0,
    fraud: 0,
    risk: {},
    statuses: {},
    activity,
  }
  for (const row of rows) {
    const d = activity.find((x) => x.date === today(row.created))
    if (!d) continue
    d.cases++
    stats.total++
    if (row.risk_level) stats.risk[row.risk_level] = (stats.risk[row.risk_level] || 0) + 1
    stats.statuses[row.status] = (stats.statuses[row.status] || 0) + 1
    if (row.risk_level === 'HIGH') {
      d.high++
      stats.high++
    }
    if (row.status === waiting) {
      d.pending++
      stats.pending++
    }
    if (row.status === 'CONFIRMED_FRAUD') {
      d.fraud++
      stats.fraud++
    }
  }
  return stats
}

function list(rows: Detail[], q: URLSearchParams) {
  const search = (q.get('q') || '').trim().toUpperCase()
  const filtered = rows.filter(
    (r) =>
      (!q.get('risk') || q.get('risk') === r.risk_level) &&
      (!q.get('status') || q.get('status') === r.status) &&
      (r.id.includes(search) || r.transaction_id.includes(search)),
  )
  const key = q.get('sort') || 'created'
  const field = key === 'probability' ? 'fraud_probability' : key
  const dir = q.get('direction') === 'asc' ? 1 : -1
  if (['id', 'amount', 'fraud_probability', 'created', 'status'].includes(field)) {
    filtered.sort((a, b) => {
      const x = a[field as keyof Detail]!,
        y = b[field as keyof Detail]!
      return (x < y ? -1 : x > y ? 1 : 0) * dir
    })
  }
  const limit = Number(q.get('limit')) || 10
  const start = ((Number(q.get('page')) || 1) - 1) * limit
  return { items: filtered.slice(start, start + limit), total: filtered.length }
}

export function workspace(data: Fixture) {
  const { cases, reserve, info, benchmark } = data
  let role: 'analyst' | 'reviewer' = 'analyst'
  function get(path: string, q: URLSearchParams) {
    switch (path) {
      case '/auth/session':
        return { id: role, username: role, role }
      case '/model/info':
        return info
      case '/evaluations':
        return [
          { id: benchmark.run, size: benchmark.size, created: cases[0].created, data: benchmark },
        ]
      case '/metrics':
        return totals(cases, Number(q.get('days')) || 14)
      case '/cases':
        return list(cases, q)
      case '/transactions':
        return reserve
          .filter((r) => r.transaction_id.startsWith(q.get('q')?.toUpperCase() || ''))
          .map((r) => r.transaction)
      default: {
        const row = cases.find((r) => path === '/cases/' + r.id)
        if (!row)
          throw Error('Case unavailable. Return to the dashboard to start another investigation.')
        return row
      }
    }
  }
  function post(path: string, body: Partial<Review & { transaction_id: string }>) {
    if (path === '/portfolio/role') {
      role = role === 'analyst' ? 'reviewer' : 'analyst'
      return get('/auth/session', new URLSearchParams())
    }
    if (path === '/cases/investigate' && role === 'analyst') {
      const existing = cases.find((c) => c.transaction_id === body.transaction_id)
      if (existing) return existing
      const i = reserve.findIndex((c) => c.transaction_id === body.transaction_id)
      if (i < 0) throw Error('Choose a sample payment.')
      const [payment] = reserve.splice(i, 1)
      payment.created = new Date().toISOString()
      cases.unshift(payment)
      return payment
    }
    const item = cases.find((c) => path === '/cases/' + c.id + '/review')
    if (!item || role !== 'reviewer' || item.status !== waiting)
      throw Error('This case cannot be reviewed.')
    const { decision, notes } = body
    if (
      !decision ||
      !['CONFIRMED_FRAUD', 'CONFIRMED_LEGITIMATE', 'ESCALATED'].includes(decision) ||
      !notes ||
      notes.trim().length < 3 ||
      notes.length > 1500
    )
      throw Error('Choose a decision and explain it.')
    item.review = { decision, notes, reviewer: role }
    item.status = decision
    item.updated = new Date().toISOString()
    item.trace.push({
      event: 'Demo review recorded',
      reviewer: role,
      previous: waiting,
      status: decision,
      time: item.updated,
    })
    return item.review
  }
  return { get, post }
}

async function openWorkspace() {
  const response = await fetch(snapshot, { credentials: 'omit' })
  if (!response.ok) throw Error('Demo data unavailable')
  return workspace(await response.json())
}
let active: ReturnType<typeof openWorkspace> | undefined
// Intercept every request in the portfolio build. Unknown routes must never reach the real API.
export const portfolioAdapter: AxiosAdapter = async (config) => {
  const local = await (active ??= openWorkspace())
  const [path, params] = (config.url || '').split('?')
  try {
    const data =
      config.method === 'get'
        ? local.get(path, new URLSearchParams(params))
        : local.post(path, JSON.parse(config.data || '{}'))
    return { data: structuredClone(data), status: 200, statusText: 'OK', headers: {}, config }
  } catch (e) {
    throw { config, response: { status: 400, data: { error: (e as Error).message } } }
  }
}
