import type { ReactNode } from 'react'
import {
  AlertCircle,
  Inbox,
  ChevronRight,
  ArrowUpRight,
  Plus,
  ArrowUpDown,
  RefreshCw,
} from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { dateTime, label, money, percent } from '../api/client'
import type { Row } from '../types'

export function State({
  error,
  busy,
  empty,
  retry,
}: {
  error?: Error | null
  busy?: boolean
  empty?: string
  retry?: () => void
}) {
  if (error)
    return (
      <div className="state" role="alert">
        <AlertCircle />
        {error.message}
        {retry && (
          <button onClick={retry}>
            <RefreshCw />
            Retry
          </button>
        )}
      </div>
    )
  if (busy) return <div className="shimmer" role="status" aria-label="Loading" />
  if (empty)
    return (
      <div className="state">
        <Inbox />
        {empty}
      </div>
    )
  return null
}
export function Heading({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="heading">
      <h1>{title}</h1>
      <div className="flex items-center gap-3 flex-wrap">{children}</div>
    </div>
  )
}
import { useStaff } from './Session'
export function NewButton() {
  if (useStaff()?.role !== 'analyst') return null
  return (
    <Link className="primary" to="/new">
      <Plus />
      New investigation
    </Link>
  )
}
export function Risk({ level }: { level: string | null }) {
  return level ? (
    <span className={'pill ' + level}>
      <i />
      {label(level)}
    </span>
  ) : (
    <>—</>
  )
}
export function Status({ value }: { value: string }) {
  return <span className={'pill ' + value}>{label(value)}</span>
}
export function CaseTable({
  rows,
  sort,
  onSort,
}: {
  rows: Row[]
  sort?: string
  onSort?: (k: string) => void
}) {
  const navigate = useNavigate()
  function heading(name: string, field: string) {
    return (
      <th>
        {onSort ? (
          <button className="plain" aria-pressed={field === sort} onClick={() => onSort(field)}>
            {name}
            <ArrowUpDown size={12} />
          </button>
        ) : (
          name
        )}
      </th>
    )
  }
  if (!rows.length) return <State empty="No cases match this view." />
  return (
    <div className="overflow-x-auto">
      <table>
        <thead>
          <tr>
            {heading('Case ID', 'id')}
            <th>Transaction ID</th>
            {heading('Amount', 'amount')}
            {heading('Fraud probability', 'probability')}
            <th>Risk level</th>
            {heading('Status', 'status')}
            {heading('Created (UTC)', 'created')}
            <th aria-label="Open" />
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id} onClick={() => navigate('/cases/' + r.id)}>
              <td>
                <Link className="caseLink" to={'/cases/' + r.id}>
                  {r.id}
                </Link>
              </td>
              <td>{r.transaction_id}</td>
              <td className="strong">{money(r.amount)}</td>
              <td className="strong">{percent(r.fraud_probability)}</td>
              <td>
                <Risk level={r.risk_level} />
              </td>
              <td>
                <Status value={r.status} />
              </td>
              <td>{dateTime(r.created)}</td>
              <td>
                <ChevronRight size={16} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
export function Pairs({ values }: { values: Record<string, unknown> }) {
  return (
    <dl>
      {Object.entries(values).map(([k, v]) => (
        <div key={k}>
          <dt>{label(k)}</dt>
          <dd>{Array.isArray(v) ? v.join(', ') || 'None' : String(v ?? '—')}</dd>
        </div>
      ))}
    </dl>
  )
}
export function More() {
  return (
    <Link to="/cases" className="more">
      View all cases <ArrowUpRight size={16} />
    </Link>
  )
}
