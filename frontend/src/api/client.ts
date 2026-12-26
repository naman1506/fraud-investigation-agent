import axios from 'axios'
import { useQuery } from '@tanstack/react-query'
import type { Cases } from '../types'

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1',
  timeout: 45000,
  withCredentials: true,
})
if (import.meta.env.MODE === 'portfolio') {
  api.defaults.adapter = async (config) =>
    (await import('../portfolio/adapter')).portfolioAdapter(config)
}
api.interceptors.request.use((config) => {
  if (
    config.method === 'post' ||
    (config.method === 'get' &&
      config.url !== '/auth/session' &&
      document.hasFocus() &&
      !document.hidden &&
      Date.now() - lastAction < 60000)
  ) {
    config.headers.set('X-Workspace', 'active')
  }
  return config
})
let lastAction = Date.now()
for (const event of ['pointerdown', 'keydown', 'scroll'])
  window.addEventListener(
    event,
    () => {
      lastAction = Date.now()
    },
    { passive: true },
  )
api.interceptors.response.use(
  (r) => r,
  (e) => {
    if (e.response?.status === 401 && e.config?.url !== '/auth/login') {
      if (e.config?.url === '/auth/session') return { data: null }
      window.dispatchEvent(new Event('session-ended'))
    }
    return Promise.reject(
      new Error(e.response?.data?.error || 'Could not reach the investigation service.'),
    )
  },
)
export function useData<T>(path: string, interval: number | false = false) {
  return useQuery<T>({
    queryKey: [path],
    queryFn: async ({ signal }) => (await api.get(path, { signal })).data,
    refetchInterval: interval,
  })
}
export const running = (status: string) => ['QUEUED', 'INVESTIGATING'].includes(status)
export const refresh = (data?: Cases) => (data?.items.some((r) => running(r.status)) ? 1500 : 15000)
export const money = (amount: number) =>
  amount.toLocaleString('en-US', { style: 'currency', currency: 'USD' })
export const percent = (n: number | null, digits = 1) =>
  n == null ? '—' : (100 * n).toFixed(digits) + '%'
export const dateTime = (v: string) =>
  new Date(v.endsWith('Z') ? v : v + 'Z').toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: 'UTC',
  })
export const label = (s: string) =>
  s
    .replaceAll('_', ' ')
    .toLowerCase()
    .replace(/^./, (x) => x.toUpperCase())
export const levels = ['HIGH', 'MEDIUM', 'LOW']
export const statuses = [
  'AWAITING_REVIEW',
  'INVESTIGATING',
  'QUEUED',
  'CONFIRMED_FRAUD',
  'CONFIRMED_LEGITIMATE',
  'ESCALATED',
  'FAILED',
]
