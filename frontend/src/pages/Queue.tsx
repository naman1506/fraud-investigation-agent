import { useSearchParams } from 'react-router-dom'
import { ArrowLeft, ArrowRight, Search } from 'lucide-react'
import { levels, statuses, label, useData } from '../api/client'
import { CaseTable, Heading, State, NewButton } from '../components/Common'
import type { Cases } from '../types'

export default function Queue({ review = false }: { review?: boolean }) {
  const [params, set] = useSearchParams()
  const page = Math.max(1, Number(params.get('page')) || 1)
  const query = new URLSearchParams(params)
  if (review) query.set('status', 'AWAITING_REVIEW')
  const list = useData<Cases>('/cases?' + query, 5000)
  function update(values: Record<string, string>) {
    const next = new URLSearchParams(params)
    next.delete('page')
    for (const [k, v] of Object.entries(values))
      if (v) next.set(k, v)
      else next.delete(k)
    set(next, { replace: true })
  }
  const sort = params.get('sort') || 'created'
  const total = list.data?.total || 0
  const pageCount = Math.max(1, Math.ceil(total / 10))
  return (
    <>
      <Heading title={review ? 'Human review' : 'Case queue'}>
        <NewButton />
      </Heading>
      <section className="panel flush">
        <div className="controls">
          <label className="searchbox">
            <Search />
            <input
              aria-label="Search cases"
              placeholder="Search case or transaction ID"
              value={params.get('q') || ''}
              maxLength={64}
              onChange={(e) => update({ q: e.target.value })}
            />
          </label>
          {!review && (
            <select
              aria-label="Status"
              value={params.get('status') || ''}
              onChange={(e) => update({ status: e.target.value })}
            >
              <option value="">All statuses</option>
              {statuses.map((v) => (
                <option value={v} key={v}>
                  {label(v)}
                </option>
              ))}
            </select>
          )}
          <select
            aria-label="Risk level"
            value={params.get('risk') || ''}
            onChange={(e) => update({ risk: e.target.value })}
          >
            <option value="">All risks</option>
            {levels.map((v) => (
              <option value={v} key={v}>
                {label(v)}
              </option>
            ))}
          </select>
          <button onClick={() => set({})}>Reset</button>
        </div>
        {list.data ? (
          <CaseTable
            rows={list.data.items}
            sort={sort}
            onSort={(s) =>
              update({
                sort: s,
                direction: sort === s && params.get('direction') !== 'asc' ? 'asc' : 'desc',
              })
            }
          />
        ) : (
          <State busy={list.isPending} error={list.error} retry={list.refetch} />
        )}
        <div className="controls">
          <span className="mr-auto">
            {total} cases · Page {page} of {pageCount}
          </span>
          <button disabled={page <= 1} onClick={() => update({ page: String(page - 1) })}>
            <ArrowLeft />
            Previous
          </button>
          <button disabled={page >= pageCount} onClick={() => update({ page: String(page + 1) })}>
            Next
            <ArrowRight />
          </button>
        </div>
      </section>
    </>
  )
}
