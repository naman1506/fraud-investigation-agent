import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
} from 'recharts'
import { Folders, Clock3, ShieldAlert, BadgeAlert, CalendarDays, ChevronDown } from 'lucide-react'
import { levels, label, useData, percent } from '../api/client'
import { CaseTable, Heading, State, More, NewButton } from '../components/Common'
import type { Cases, Metrics, Activity } from '../types'

const colors = ['#f35d69', '#f8b43c', '#22b894']
const cards = [
  { title: 'Total cases', icon: Folders, key: 'cases', color: '#5260ed', to: '/cases' },
  { title: 'Pending reviews', icon: Clock3, key: 'pending', color: '#e79711', to: '/review' },
  { title: 'High risk', icon: ShieldAlert, key: 'high', color: '#ed5264', to: '/cases?risk=HIGH' },
  {
    title: 'Confirmed fraud',
    icon: BadgeAlert,
    key: 'fraud',
    color: '#9055e8',
    to: '/cases?status=CONFIRMED_FRAUD',
  },
] as const

function Spark({ data, field, color }: { data: Activity[]; field: string; color: string }) {
  return (
    <div className="spark" aria-hidden="true">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 3, right: 0, bottom: 2, left: 0 }}>
          <defs>
            <linearGradient id={field} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={color} stopOpacity={0.23} />
              <stop offset="100%" stopColor={color} stopOpacity={0} />
            </linearGradient>
          </defs>
          <YAxis domain={[0, (n: number) => Math.max(n, 1)]} hide />
          <Area
            type="monotone"
            dataKey={field}
            stroke={color}
            strokeWidth={2}
            fill={'url(#' + field + ')'}
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}

function Distribution({ risk }: { risk: Metrics['risk'] }) {
  const parts = levels.map((name, i) => ({ name, value: risk[name] || 0, color: colors[i] }))
  const total = parts.reduce((sum, p) => sum + p.value, 0)
  return (
    <section className="panel distribution">
      <h2>Risk distribution</h2>
      {total ? (
        <div className="distributionBody">
          <div className="ring">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={parts.filter((p) => p.value)}
                  dataKey="value"
                  innerRadius="72%"
                  outerRadius="96%"
                  startAngle={90}
                  endAngle={-270}
                  strokeWidth={0}
                  paddingAngle={2}
                  cornerRadius={4}
                  isAnimationActive={false}
                >
                  {parts
                    .filter((p) => p.value)
                    .map((p) => (
                      <Cell key={p.name} fill={p.color} />
                    ))}
                </Pie>
              </PieChart>
            </ResponsiveContainer>
            <div>
              <strong>{total}</strong>
              <span>Scored cases</span>
            </div>
          </div>
          <div className="breakdown">
            {parts.map((p) => (
              <Link key={p.name} to={'/cases?risk=' + p.name}>
                <i style={{ background: p.color }} />
                {label(p.name)} risk <b>{p.value}</b>
                <span>{percent(p.value / total, 0)}</span>
              </Link>
            ))}
          </div>
        </div>
      ) : (
        <State empty="No scored cases." />
      )}
    </section>
  )
}
function ActivityChart({ data }: { data: Activity[] }) {
  return (
    <section className="panel">
      <div className="sectionHead">
        <h2>Investigation activity</h2>
        <div className="legend">
          <i />
          Total cases
          <i />
          High risk
        </div>
      </div>
      <div className="activity">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 10, right: 18, left: -20, bottom: 0 }}>
            <defs>
              <linearGradient id="fillActivity" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#6266f9" stopOpacity={0.24} />
                <stop offset="100%" stopColor="#6266f9" stopOpacity={0.015} />
              </linearGradient>
            </defs>
            <CartesianGrid vertical={false} stroke="#e5e9f2" strokeDasharray="4 4" />
            <XAxis
              dataKey="date"
              tickFormatter={(d) =>
                new Date(d + 'T12:00').toLocaleDateString('en-US', {
                  month: 'short',
                  day: 'numeric',
                })
              }
              tickLine={false}
              axisLine={false}
              tickMargin={12}
              minTickGap={20}
              interval="preserveStartEnd"
            />
            <YAxis tickLine={false} axisLine={false} allowDecimals={false} />
            <Tooltip contentStyle={{ borderRadius: 10, borderColor: '#eee', fontSize: 13 }} />
            <Area
              dataKey="cases"
              name="Total cases"
              type="monotone"
              stroke="#5359ec"
              strokeWidth={2.7}
              fill="url(#fillActivity)"
              isAnimationActive={false}
            />
            <Area
              dataKey="high"
              name="High risk"
              type="monotone"
              stroke="#f36371"
              strokeWidth={2.2}
              fill="none"
              isAnimationActive={false}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </section>
  )
}
export default function Dashboard() {
  const [days, setDays] = useState(14)
  const metrics = useData<Metrics>('/metrics?days=' + days, 15000)
  const recent = useData<Cases>('/cases?limit=6', 8000)
  const m = metrics.data
  return (
    <>
      <Heading title="Dashboard">
        <label className="period">
          <CalendarDays />
          <select
            aria-label="Dashboard period"
            value={days}
            onChange={(e) => setDays(+e.target.value)}
          >
            {[7, 14, 30, 90].map((n) => (
              <option key={n} value={n}>
                Last {n} days
              </option>
            ))}
          </select>
          <ChevronDown />
        </label>
        <NewButton />
      </Heading>
      {m ? (
        <>
          <div className="stats">
            {cards.map(({ title, icon: Icon, color, key, to }) => (
              <Link className="panel stat" to={to} key={key}>
                <div className="statTitle">
                  <span style={{ background: color + '17', color }}>
                    <Icon size={19} />
                  </span>
                  {title}
                </div>
                <strong>{(key === 'cases' ? m.total : m[key]).toLocaleString()}</strong>
                <Spark data={m.activity} field={key} color={color} />
              </Link>
            ))}
          </div>
          <div className="charts">
            <ActivityChart data={m.activity} />
            <Distribution risk={m.risk} />
          </div>
        </>
      ) : (
        <State busy={metrics.isPending} error={metrics.error} retry={metrics.refetch} />
      )}
      <section className="panel flush">
        <div className="sectionHead">
          <h2>Recent investigations</h2>
          <More />
        </div>
        {recent.data ? (
          <CaseTable rows={recent.data.items} />
        ) : (
          <State error={recent.error} busy={recent.isPending} retry={recent.refetch} />
        )}
      </section>
    </>
  )
}
