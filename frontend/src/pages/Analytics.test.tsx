import { env } from 'node:process'
import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Analytics, Settings } from './Analytics'
import { api } from '../api/client'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})
for (const [path, Page, title] of [
  ['/evaluations', Analytics, 'Detection performance'],
  ['/model/info', Settings, 'Feature importance'],
] as const) {
  it.runIf(import.meta.env.VITE_TEST_API === 'yes')(
    'renders the running API contract for ' + path,
    async () => {
      const base = api.getUri({ url: '/auth/' })
      const auth = await fetch(base + 'login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Workspace': 'active' },
        body: JSON.stringify({ username: env.TEST_LOGIN, password: env.TEST_PASSWORD }),
      })
      expect(auth.ok).toBe(true)
      const cookie = auth.headers.get('set-cookie')!.split(';')[0]
      const response = await fetch(api.getUri({ url: path }), { headers: { cookie } })
      await fetch(base + 'logout', { method: 'POST', headers: { cookie, 'X-Workspace': 'active' } })
      expect(response.ok).toBe(true)
      const data = await response.json()
      vi.spyOn(api, 'get').mockImplementation(
        async (url) =>
          ({ data: url === path ? data : { queue: {}, http: {}, local_workers: 0 } }) as Awaited<
            ReturnType<typeof api.get>
          >,
      )
      render(
        <QueryClientProvider client={new QueryClient()}>
          <Page />
        </QueryClientProvider>,
      )
      expect(await screen.findByText(title)).toBeTruthy()
    },
  )
}
