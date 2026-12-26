import { createRoot } from 'react-dom/client'
import { BrowserRouter, HashRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import '@fontsource-variable/inter/wght.css'
import './style.css'
import App from './App'
import { SessionGate } from './components/Session'
import './auth.css'
const Router = import.meta.env.MODE === 'portfolio' ? HashRouter : BrowserRouter
const client = new QueryClient({ defaultOptions: { queries: { retry: 1, staleTime: 1500 } } })
createRoot(document.getElementById('root')!).render(
  <QueryClientProvider client={client}>
    <Router>
      <SessionGate>
        <App />
      </SessionGate>
    </Router>
  </QueryClientProvider>,
)
