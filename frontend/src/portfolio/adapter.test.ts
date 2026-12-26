import { describe, expect, it } from 'vitest'
import { workspace } from './adapter'
import source from '../../demo/portfolio.json?raw'
import type { Cases, Detail, Metrics, Receipt, Evaluation } from '../types'

describe('Public portfolio', () => {
  it('replays a real offline report, separates views and isolates decisions', () => {
    const demo = workspace(JSON.parse(source))
    const params = new URLSearchParams()
    const before = demo.get('/metrics', params) as Metrics
    const payments = demo.get('/transactions', params) as Receipt[]
    const payment = payments[0]
    const item = demo.post('/cases/investigate', {
      transaction_id: payment.transaction_id,
    }) as Detail
    expect(item.report?.summary).toBeTruthy()
    expect(item.prediction?.top_factors.length).toBeGreaterThan(0)
    const path = '/cases/' + item.id
    const input = { decision: 'ESCALATED', notes: 'Verify with the customer.' }
    expect(() => demo.post(path + '/review', input)).toThrow()
    demo.post('/portfolio/role', {})
    demo.post(path + '/review', input)
    expect(() => demo.post(path + '/review', input)).toThrow()
    expect((demo.get(path, params) as Detail).review?.notes).toBe(input.notes)
    expect((demo.get('/metrics', params) as Metrics).pending).toBe(before.pending)
    const clean = workspace(JSON.parse(source))
    expect((clean.get('/transactions', params) as Receipt[])[0]).toEqual(payment)
  })
  it('supports risk filters, pagination, evidence and the full benchmark', () => {
    const demo = workspace(JSON.parse(source))
    const rows = demo.get(
      '/cases',
      new URLSearchParams('risk=HIGH&limit=5&sort=amount&direction=asc'),
    ) as Cases
    expect(rows.items).toHaveLength(5)
    expect(rows.items.every((r) => r.risk_level === 'HIGH')).toBe(true)
    expect(rows.items[0].amount).toBeLessThanOrEqual(rows.items[4].amount)
    for (const row of rows.items) {
      const item = demo.get('/cases/' + row.id, new URLSearchParams()) as Detail
      expect(item.evidence.length).toBeGreaterThan(0)
      expect(item.transaction).not.toHaveProperty('fraud_label')
      expect(item.transaction).not.toHaveProperty('dispute')
    }
    const [run] = demo.get('/evaluations', new URLSearchParams()) as Evaluation[]
    expect(run.size).toBe(4500)
    expect(run.data.full_holdout).toBe(true)
    expect(run.data.systems.ml.tp).toBe(71)
  })
})
