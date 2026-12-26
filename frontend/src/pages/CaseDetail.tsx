import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, FileText, ScanSearch, History, BrainCircuit, ChevronDown } from 'lucide-react'
import { api, dateTime, money, percent, label, running } from '../api/client'
import { Heading, Pairs, State, Risk, Status } from '../components/Common'
import { useStaff } from '../components/Session'
import { ReviewForm } from '../components/Review'
import type { Detail } from '../types'

function Evidence({ rows }: { rows: Detail['evidence'] }) {
  return (
    <section className="panel">
      <h2>
        <ScanSearch />
        Collected evidence
      </h2>
      {rows.map((e) => (
        <details key={e.id} id={e.id} open>
          <summary>
            <b>{label(e.tool)}</b>
            <span>
              {e.id} · {e.duration_ms.toFixed(1)} ms
            </span>
            <ChevronDown size={16} />
          </summary>
          {e.data.matches ? (
            e.data.matches.length ? (
              e.data.matches.map((m) => (
                <article key={m.id}>
                  <b>
                    {m.id} · {percent(m.similarity)} similarity
                  </b>
                  <p>{m.summary}</p>
                  {m.decision && (
                    <small>
                      {m.decision} · {m.decided_at} UTC
                    </small>
                  )}
                </article>
              ))
            ) : (
              <p>No prior matches.</p>
            )
          ) : (
            <Pairs values={e.data} />
          )}
        </details>
      ))}
      {!rows.length && <p>No evidence available.</p>}
    </section>
  )
}
function Analysis({ item }: { item: Detail }) {
  const report = item.report
  if (!report)
    return (
      <section className="panel">
        <h2>Report unavailable</h2>
        <p>
          This case requires manual investigation. Review the available evidence and execution
          history.
        </p>
      </section>
    )
  return (
    <section className="panel report">
      <h2>
        <FileText />
        Investigation report
      </h2>
      <div className="recommend">
        <b>{label(report.recommended_action)}</b> · {label(report.confidence)} confidence
      </div>
      <p>{report.summary}</p>
      {['suspicious', 'legitimate', 'context'].map((kind) => (
        <div key={kind}>
          <h3>{label(kind)} indicators</h3>
          {report.indicators.some((i) => i.kind === kind) ? (
            report.indicators
              .filter((i) => i.kind === kind)
              .map((i) => (
                <div className="finding" key={i.evidence_id + i.text}>
                  {i.text}
                  <a
                    href={'#' + i.evidence_id}
                    onClick={() => document.getElementById(i.evidence_id)?.setAttribute('open', '')}
                  >
                    {i.evidence_id}
                  </a>
                </div>
              ))
          ) : (
            <p>None cited</p>
          )}
        </div>
      ))}
      <h3>Scope and limitations</h3>
      {report.limitations.map((l) => (
        <p key={l}>{l}</p>
      ))}
      <Pairs
        values={{
          missing_evidence: report.missing_evidence,
          policy_references: report.policy_refs,
          model_version: report.model_version,
          investigated_at: dateTime(report.investigated_at) + ' UTC',
        }}
      />
    </section>
  )
}
export default function CaseDetail() {
  const actor = useStaff()!
  const { id } = useParams()
  const route = '/cases/' + id
  const result = useQuery<Detail>({
    queryKey: [route],
    queryFn: async () => (await api.get(route)).data,
    refetchInterval: (q) => (running(q.state.data?.status ?? 'QUEUED') ? 1300 : false),
  })
  const item = result.data
  if (!item) return <State busy={result.isPending} error={result.error} retry={result.refetch} />
  return (
    <>
      <Link className="back" to="/cases">
        <ArrowLeft size={16} />
        Case queue
      </Link>
      <Heading title={item.id}>
        <Risk level={item.risk_level} />
        <Status value={item.status} />
      </Heading>
      <section className="panel facts">
        <Pairs
          values={{
            transaction: item.transaction_id,
            amount: money(item.amount),
            merchant: item.category,
            probability: percent(item.fraud_probability, 2),
            agent: item.provider === 'fake' ? 'Offline demo' : 'Gemini',
          }}
        />
      </section>
      {running(item.status) ? (
        <section className="panel">
          <h2>Investigation in progress</h2>
          <State busy />
        </section>
      ) : item.status === 'FAILED' ? (
        <section className="panel" role="alert">
          Processing failed. Check the execution history below.
        </section>
      ) : null}
      <div className="split">
        <div className="stack">
          {!running(item.status) && item.status !== 'FAILED' && <Analysis item={item} />}
          <Evidence rows={item.evidence} />
          <section className="panel">
            <h2>
              <History />
              Execution history
            </h2>
            <ol className="timeline">
              {item.trace.map((step, i) => (
                <li key={i}>
                  <b>{step.event}</b> {step.id} {step.reviewer}
                  <span>{dateTime(step.time)} UTC</span>
                  {step.previous && (
                    <small>
                      {label(step.previous)} → {label(step.status!)}
                    </small>
                  )}
                </li>
              ))}
            </ol>
            {item.usage && <Pairs values={item.usage} />}
          </section>
        </div>
        <div className="stack">
          {item.status === 'AWAITING_REVIEW' &&
            (actor.role === 'reviewer' ? (
              <ReviewForm id={item.id} reviewer={actor.username} />
            ) : (
              <section className="panel">
                <h2>Awaiting independent review</h2>
                <p>
                  {import.meta.env.MODE === 'portfolio'
                    ? 'Use Switch to reviewer above to decide this case.'
                    : 'A reviewer must sign in to record a decision.'}
                </p>
              </section>
            ))}
          {item.review && (
            <section className="panel">
              <h2>Reviewer decision</h2>
              <Pairs values={{ ...item.review, reviewed_at: dateTime(item.updated) + ' UTC' }} />
            </section>
          )}
          {item.prediction && (
            <section className="panel">
              <h2>
                <BrainCircuit />
                XGBoost prediction
              </h2>
              <p>{item.prediction.model_version} · SHAP log-odds</p>
              {item.prediction.top_factors.map((f) => (
                <div className="factor" key={f.feature}>
                  <span>{label(f.feature)}</span>
                  <b style={{ color: f.impact > 0 ? '#d93852' : '#068661' }}>
                    {f.impact > 0 ? '+' : ''}
                    {f.impact.toFixed(3)}
                  </b>
                </div>
              ))}
            </section>
          )}
          <section className="panel">
            <h2>Transaction details</h2>
            <Pairs values={item.transaction} />
          </section>
        </div>
      </div>
    </>
  )
}
