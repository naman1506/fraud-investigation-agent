import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { useStaff, type Staff } from '../components/Session'
import { api } from '../api/client'
import { ArrowRight, RotateCcw } from 'lucide-react'
import './portfolio.css'

export function PortfolioBar() {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const staff = useStaff()!
  const cache = useQueryClient()
  const analyst = staff.role === 'analyst'
  async function changeRole() {
    await cache.cancelQueries({ queryKey: ['identity'] })
    const { data } = await api.post<Staff>('/portfolio/role')
    cache.setQueryData(['identity'], data)
    if (pathname === '/new') navigate('/review')
  }
  return (
    <section className="portfolio" aria-label="Interactive demo">
      <div>
        <strong>Interactive demo · {analyst ? 'Analyst' : 'Reviewer'}</strong>
        <p>Synthetic payments with precomputed model reports. Changes stay here until refresh.</p>
      </div>
      <div className="demoButtons">
        {pathname === '/' && (
          <Link to={analyst ? '/new' : '/review'}>
            {analyst ? 'Investigate a payment' : 'Open reviews'} <ArrowRight size={15} />
          </Link>
        )}
        <button onClick={changeRole}>Switch to {analyst ? 'reviewer' : 'analyst'}</button>
        <button aria-label="Reset demo" title="Reset demo" onClick={() => window.location.reload()}>
          <RotateCcw size={15} />
        </button>
      </div>
    </section>
  )
}
