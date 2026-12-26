import {
  createContext,
  useContext,
  useEffect,
  useState,
  type FormEvent,
  type ReactNode,
} from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { ShieldCheck, ArrowRight, LockKeyhole, UserRound, LogOut } from 'lucide-react'
import { api } from '../api/client'
import { State as SessionState } from './Common'

export type Staff = { id: string; username: string; role: 'analyst' | 'reviewer' }
const Who = createContext<Staff | null>(null)
export function useStaff() {
  return useContext(Who)
}

function SignIn({ onLogin }: { onLogin: (account: Staff) => void }) {
  const [message, show] = useState('')
  const [submitting, busy] = useState(false)
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const fields = new FormData(e.currentTarget)
    busy(true)
    show('')
    try {
      const result = await api.post<Staff>('/auth/login', Object.fromEntries(fields))
      onLogin(result.data)
    } catch (error) {
      show((error as Error).message)
    } finally {
      busy(false)
    }
  }
  return (
    <div className="signin">
      <section>
        <div className="identityBrand">
          <ShieldCheck size={30} />
          FraudLens
        </div>
        <div className="panel">
          <h1>Sign in to your workspace</h1>
          <p>Use your analyst or reviewer account.</p>
          <form className="stack" onSubmit={submit}>
            <label>
              <span>
                <UserRound size={16} />
                Username
              </span>
              <input
                autoFocus
                required
                name="username"
                autoComplete="username"
                maxLength={50}
                placeholder="Your username"
              />
            </label>
            <label>
              <span>
                <LockKeyhole size={16} />
                Password
              </span>
              <input
                type="password"
                name="password"
                required
                maxLength={256}
                autoComplete="current-password"
                placeholder="Your password"
              />
            </label>
            {message && <div role="alert">{message}</div>}
            <button className="primary" disabled={submitting}>
              {submitting ? 'Signing in…' : 'Sign in'}
              <ArrowRight />
            </button>
          </form>
        </div>
        <details className="setup">
          <summary>First time here?</summary>
          <p>
            A workspace operator creates accounts in the project terminal. Use different people for
            investigation and review.
          </p>
          <code>python -m scripts.users create yourname --role analyst</code>
        </details>
        <small>Fraud Investigation Agent · Synthetic data only</small>
      </section>
    </div>
  )
}

export function SignOut() {
  const [message, show] = useState('')
  const [busy, set] = useState(false)
  async function logout() {
    set(true)
    try {
      await api.post('/auth/logout')
      window.dispatchEvent(new Event('session-ended'))
    } catch (error) {
      show((error as Error).message)
      set(false)
    }
  }
  return (
    <>
      <button
        type="button"
        aria-label="Sign out"
        title="Sign out"
        className="plain exit"
        disabled={busy}
        onClick={logout}
      >
        <LogOut />
      </button>
      {message && <small role="alert">{message}</small>}
    </>
  )
}

export function SessionGate({ children }: { children: ReactNode }) {
  const cache = useQueryClient()
  const session = useQuery<Staff | null>({
    queryKey: ['identity'],
    queryFn: async ({ signal }) => (await api.get('/auth/session', { signal })).data,
    retry: false,
    refetchInterval: (q) => (q.state.data ? 60000 : false),
    refetchOnWindowFocus: 'always',
  })
  useEffect(() => {
    const forget = () => {
      cache.removeQueries({ predicate: (q) => q.queryKey[0] !== 'identity' })
      cache.setQueryData(['identity'], null)
      localStorage.setItem('workspace-signout', Date.now().toString())
    }
    const remote = (e: StorageEvent) => {
      if (e.key === 'workspace-signout') window.location.reload()
    }
    window.addEventListener('storage', remote)
    window.addEventListener('session-ended', forget)
    return () => {
      window.removeEventListener('session-ended', forget)
      window.removeEventListener('storage', remote)
    }
  }, [cache])
  if (session.isError || session.isPending)
    return <SessionState error={session.error} busy={session.isPending} retry={session.refetch} />
  if (!session.data)
    return (
      <SignIn
        onLogin={(user) => {
          cache.removeQueries({ predicate: (q) => q.queryKey[0] !== 'identity' })
          cache.setQueryData(['identity'], user)
        }}
      />
    )
  return (
    <Who.Provider key={session.data.id} value={session.data}>
      {children}
    </Who.Provider>
  )
}
