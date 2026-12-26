import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { Search, ArrowRight, Play } from 'lucide-react'
import { api, money, useData, dateTime } from '../api/client'
import { Heading, State } from '../components/Common'
import type { Receipt, Row } from '../types'

export default function Submit() {
  const [manual, toggle] = useState(false)
  const [requestKey, replaceKey] = useState(() => crypto.randomUUID())
  const [q, set] = useState('')
  const list = useData<Receipt[]>('/transactions?q=' + encodeURIComponent(q))
  const navigate = useNavigate()
  const client = useQueryClient()
  const start = useMutation({
    mutationFn: async (input: FormData | string) => {
      let id = input
      // Reuse a payment key after a network interruption, even when the case request failed.
      if (typeof input !== 'string') {
        const tx = await api.post<Receipt>(
          '/transactions',
          { ...Object.fromEntries(input), amount: Number(input.get('amount')) },
          { headers: { 'Idempotency-Key': requestKey } },
        )
        id = tx.data.transaction_id
      }
      return (
        await api.post<Row>(
          '/cases/investigate',
          { transaction_id: id },
          { headers: { 'Idempotency-Key': String(id) } },
        )
      ).data
    },
    onError: (e) => toast.error(e.message),
    onSuccess: (r) => {
      client.invalidateQueries()
      toast.success(
        import.meta.env.MODE === 'portfolio'
          ? 'Offline investigation replayed'
          : 'Investigation queued',
      )
      navigate('/cases/' + r.id)
    },
  })
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    start.mutate(new FormData(e.currentTarget))
  }
  return (
    <>
      <Heading title="New investigation" />
      <section className="panel">
        {import.meta.env.MODE === 'portfolio' ? (
          <p className="p-4">
            Select a synthetic payment to replay its precomputed investigation. Switch to reviewer
            on the report to record your decision.
          </p>
        ) : (
          <div className="tabs">
            <button aria-pressed={!manual} onClick={() => toggle(false)}>
              Existing transaction
            </button>
            <button aria-pressed={manual} onClick={() => toggle(true)}>
              Manual entry
            </button>
          </div>
        )}
        {manual ? (
          <form onSubmit={submit} onChange={() => replaceKey(crypto.randomUUID())} className="form">
            <p className="col-span-full">
              Synthetic payments only. Use IDs from the local demo ledger.
            </p>
            {Object.entries({
              customer_id: 'CU0001',
              merchant_id: 'ME0002',
              device_id: 'DV0001',
            }).map(([field, value]) => (
              <label key={field}>
                {field.replace('_id', ' ID')}
                <input
                  required
                  name={field}
                  pattern={value.slice(0, 2) + '[0-9]{4,12}'}
                  defaultValue={value}
                />
              </label>
            ))}
            <label>
              Amount (USD)
              <input
                type="number"
                required
                name="amount"
                min=".01"
                max="1000000"
                step=".01"
                placeholder="0.00"
              />
            </label>
            <label>
              Channel
              <select name="channel">
                {['App', 'Web', 'POS'].map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
            </label>
            <label>
              Region
              <select name="region">
                {['North', 'East', 'West', 'South', 'Central'].map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
            </label>
            <label className="col-span-full">
              Description (optional)
              <input name="description" maxLength={240} />
            </label>
            <button disabled={start.isPending} className="primary">
              <Play />
              {start.isPending ? 'Submitting…' : 'Start investigation'}
            </button>
          </form>
        ) : (
          <>
            <div className="controls">
              <label className="searchbox">
                <Search />
                <input
                  aria-label="Find a transaction"
                  maxLength={34}
                  placeholder="Search synthetic transaction IDs"
                  value={q}
                  onChange={(e) => set(e.target.value.toUpperCase())}
                />
              </label>
            </div>
            <State
              busy={list.isPending}
              error={list.error}
              retry={list.refetch}
              empty={list.data?.length === 0 ? 'No unassigned payments found.' : ''}
            />
            {list.data?.map((row) => (
              <button
                key={row.transaction_id}
                disabled={start.isPending}
                className="txrow"
                onClick={() => start.mutate(row.transaction_id)}
              >
                <b>{row.transaction_id}</b>
                <span>{row.merchant_category}</span>
                <span>{dateTime(row.timestamp)} UTC</span>
                <b>{money(row.amount)}</b>
                <ArrowRight />
              </button>
            ))}
          </>
        )}
      </section>
    </>
  )
}
