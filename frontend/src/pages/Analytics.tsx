import { useState } from 'react'
import { dateTime, label, percent, useData } from '../api/client'
import { Heading, Pairs, State } from '../components/Common'
import type { Evaluation, Info, Scores } from '../types'

export function Analytics() {
  const evaluations = useData<Evaluation[]>('/evaluations')
  const [selected, set] = useState('')
  const row = evaluations.data?.find((r) => r.id === selected) || evaluations.data?.[0]
  const q = row?.data.quality
  const columns: (keyof Scores)[] = [
    'precision',
    'recall',
    'f1',
    'fpr',
    'pr_auc',
    'mean_ms',
    'median_ms',
    'tp',
    'fp',
    'tn',
    'fn',
  ]
  return (
    <>
      <Heading title="Evaluation">
        {row && (
          <select aria-label="Evaluation run" value={row.id} onChange={(e) => set(e.target.value)}>
            {evaluations.data?.map((e) => (
              <option key={e.id} value={e.id}>
                {dateTime(e.created)} UTC · {e.size} payments · {e.data.provider}
              </option>
            ))}
          </select>
        )}
      </Heading>
      {row && q ? (
        <>
          <section className="panel flush">
            <div className="sectionHead">
              <h2>Detection performance</h2>
              <span>{row.data.version}</span>
            </div>
            <div className="overflow-x-auto">
              <table>
                <thead>
                  <tr>
                    <th>Metric</th>
                    {Object.keys(row.data.systems).map((k) => (
                      <th key={k}>{label(k)}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {columns.map((k) => (
                    <tr key={k}>
                      <td>
                        {k === 'pr_auc'
                          ? 'PR-AUC (average precision)'
                          : k === 'fpr'
                            ? 'False positive rate'
                            : k.length <= 2
                              ? k.toUpperCase()
                              : label(k)}
                      </td>
                      {Object.entries(row.data.systems).map(([s, values]) => (
                        <td key={s}>
                          {k.endsWith('ms')
                            ? values[k].toFixed(2) + ' ms'
                            : k.length === 2
                              ? values[k]
                              : percent(values[k], 2)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <div className="split">
            <section className="panel">
              <h2>Investigation quality</h2>
              <Pairs
                values={{
                  mode: row.data.provider === 'fake' ? 'Offline planner' : 'Gemini',
                  sample_size: row.size,
                  scope: row.data.full_holdout ? 'Full holdout' : 'Sample',
                  positives: row.data.cohort?.positives,
                  hybrid_f1_change: row.data.paired_f1?.delta.toFixed(4),
                  paired_95_percent_interval: row.data.paired_f1
                    ? [row.data.paired_f1.low.toFixed(4), row.data.paired_f1.high.toFixed(4)]
                    : undefined,
                  completed_reports: percent(q.completion),
                  valid_citations: percent(q.validity),
                  mean_tool_calls: q.calls.toFixed(2),
                  tool_failure_rate: percent(q.failure),
                  input_tokens: q.tokens_in,
                  output_tokens: q.tokens_out,
                  estimated_llm_cost: q.cost == null ? 'Unavailable' : '$' + q.cost.toFixed(6),
                }}
              />
            </section>
            <section className="panel">
              <h2>Tool usage</h2>
              <Pairs values={q.tools} />
            </section>
          </div>
        </>
      ) : (
        <State
          busy={evaluations.isPending}
          error={evaluations.error}
          retry={evaluations.refetch}
          empty="No stored evaluations. Run the evaluation script to compare systems."
        />
      )}
    </>
  )
}
function Operations() {
  const stats = useData<{
    queue: Record<string, number>
    http: Record<string, number>
    local_workers: number
  }>('/operations', 10000)
  return (
    <section className="panel">
      <h2>Service health</h2>
      {stats.data ? (
        <>
          <Pairs values={{ ...stats.data.queue, local_workers: stats.data.local_workers }} />
          <h3>HTTP traffic · Current instance</h3>
          <Pairs values={stats.data.http} />
        </>
      ) : (
        <State busy={stats.isPending} error={stats.error} retry={stats.refetch} />
      )}
    </section>
  )
}

export function Settings() {
  const info = useData<Info>('/model/info')
  const i = info.data
  return (
    <>
      <Heading title="Settings" />
      {i ? (
        <div className="split">
          <div className="stack">
            <section className="panel">
              <h2>Agent configuration</h2>
              <Pairs
                values={{
                  environment: i.environment,
                  provider: i.provider,
                  model: i.model,
                  embeddings: i.embedding,
                  tool_limit: i.max_tools,
                  data: 'Synthetic USD payments',
                }}
              />
            </section>
            {import.meta.env.MODE !== 'portfolio' && <Operations />}
            <section className="panel">
              <h2>XGBoost</h2>
              <Pairs
                values={{
                  version: i.metadata.version,
                  risk_threshold: percent(i.metadata.threshold, 3),
                  tree_depth: i.metadata.depth,
                  validation_ap: percent(i.metadata.validation_ap),
                  validation_brier: i.metadata.validation_brier.toFixed(5),
                  split_boundaries: i.metadata.splits,
                }}
              />
            </section>
          </div>
          <section className="panel">
            <h2>Feature importance</h2>
            <Pairs
              values={Object.fromEntries(
                Object.entries(i.metadata.importance)
                  .sort((a, b) => b[1] - a[1])
                  .map(([k, v]) => [k, percent(v)]),
              )}
            />
          </section>
        </div>
      ) : (
        <State busy={info.isPending} error={info.error} retry={info.refetch} />
      )}
    </>
  )
}
