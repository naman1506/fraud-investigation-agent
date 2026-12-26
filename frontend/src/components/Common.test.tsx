import { afterEach, describe, it, expect, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { CaseTable, State } from './Common'
import { ReviewForm } from './Review'
import { api } from '../api/client'
import Queue from '../pages/Queue'
import CaseDetail from '../pages/CaseDetail'
import { SessionGate, SignOut } from './Session'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})
function mount(element: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>{element}</MemoryRouter>
    </QueryClientProvider>,
  )
}
describe('investigations', () => {
  it('removes the previous case data and switches review permissions on sign-in', async () => {
    const analyst = { id: 'a', username: 'alex', role: 'analyst' }
    const reviewer = { id: 'b', username: 'sam', role: 'reviewer' }
    const item = {
      id: 'FI-001',
      amount: 10,
      status: 'AWAITING_REVIEW',
      evidence: [],
      trace: [],
      transaction: {},
    }
    const get = vi.spyOn(api, 'get')
    get.mockResolvedValueOnce({ data: analyst }).mockResolvedValue({ data: item })
    vi.spyOn(api, 'post')
      .mockResolvedValueOnce({ data: null })
      .mockResolvedValueOnce({ data: reviewer })
    mount(
      <SessionGate>
        <SignOut />
        <CaseDetail />
      </SessionGate>,
    )
    expect(await screen.findByText('Awaiting independent review')).toBeTruthy()
    expect(screen.queryByLabelText('Decision')).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'Sign out' }))
    const login = await screen.findByRole('button', { name: 'Sign in' })
    expect(screen.queryByText('FI-001')).toBeNull()
    fireEvent.change(screen.getByLabelText('Username'), { target: { value: 'sam' } })
    fireEvent.change(screen.getByLabelText('Password'), {
      target: { value: 'synthetic test password' },
    })
    fireEvent.click(login)
    expect(await screen.findByLabelText('Decision')).toBeTruthy()
    expect((screen.getByLabelText('Reviewer') as HTMLInputElement).value).toBe('sam')
    expect(get.mock.calls.filter(([url]) => url.startsWith('/cases/'))).toHaveLength(2)
  })
  it('renders a navigable case with model outputs', () => {
    mount(
      <CaseTable
        rows={[
          {
            id: 'FI-001',
            transaction_id: 'TX000001',
            category: 'Retail',
            merchant: 'ME0001',
            amount: 120,
            created: '2026-01-01T00:00:00',
            provider: 'fake',
            risk_level: 'HIGH',
            fraud_probability: 0.5,
            status: 'AWAITING_REVIEW',
          },
        ]}
      />,
    )
    expect(screen.getByRole('link', { name: 'FI-001' }).getAttribute('href')).toBe('/cases/FI-001')
    expect(screen.getByText('50.0%')).toBeTruthy()
    expect(screen.getByText('Awaiting review')).toBeTruthy()
  })
  it('displays an empty queue', () => {
    mount(<CaseTable rows={[]} />)
    expect(screen.getByText(/no cases/i)).toBeTruthy()
  })
  it('announces loading', () => {
    mount(<State busy />)
    expect(screen.getByRole('status')).toBeTruthy()
  })
  it('renders errors and retries', () => {
    const retry = vi.fn()
    mount(<State error={new Error('Failed')} retry={retry} />)
    expect(screen.getByRole('alert').textContent).toContain('Failed')
    fireEvent.click(screen.getByText('Retry'))
    expect(retry).toHaveBeenCalledOnce()
  })
  it('handles a rejected queue request', async () => {
    vi.spyOn(api, 'get').mockRejectedValue(new Error('Connection failed'))
    mount(<Queue />)
    expect((await screen.findByRole('alert')).textContent).toContain('Connection failed')
  })
  it('requires an analyst decision and substantive notes before confirmation', () => {
    const send = vi.spyOn(api, 'post')
    mount(<ReviewForm id="FI-A" reviewer="test-reviewer" />)
    fireEvent.change(screen.getByLabelText('Decision'), { target: { value: 'ESCALATED' } })
    fireEvent.change(screen.getByLabelText('Review notes'), { target: { value: '    ' } })
    fireEvent.click(screen.getByText('Submit review'))
    expect(screen.getByRole('alert')).toBeTruthy()
    expect(send).not.toHaveBeenCalled()
  })
})
