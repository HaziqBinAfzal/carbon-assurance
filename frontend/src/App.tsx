import { useEffect, useState } from 'react'
import {
  BrowserRouter, Routes, Route, Navigate,
} from 'react-router-dom'
import {
  QueryClient, QueryClientProvider,
} from '@tanstack/react-query'
import { api, setToken } from './lib/api'
import Login from './pages/Login'
import Layout from './components/Layout'
import Architecture from './pages/Architecture'

const client = new QueryClient()

function PendingWorkspace({ title }: { title: string }) {
  return (
    <section className="page">
      <div className="page-heading">
        <div>
          <span className="eyebrow">DOMAIN WORKSPACE</span>
          <h1>{title}</h1>
          <p>Frontend integration is pending.</p>
        </div>
      </div>
      <div className="panel">
        This workspace will be connected to its backend API
        in the next implementation batch.
      </div>
    </section>
  )
}

export default function App() {
  const [authenticated, setAuthenticated] = useState(false)

  useEffect(() => {
    function expired() {
      setAuthenticated(false)
      client.clear()
    }

    window.addEventListener('session-expired', expired)

    return () => {
      window.removeEventListener('session-expired', expired)
    }
  }, [])

  async function logout() {
    try {
      await api('/api/auth/logout', {
        method: 'POST',
        body: '{}',
      })
    } finally {
      setToken(null)
      client.clear()
      setAuthenticated(false)
    }
  }

  return (
    <QueryClientProvider client={client}>
      <BrowserRouter>
        {!authenticated ? (
          <Login onLogin={() => setAuthenticated(true)} />
        ) : (
          <Routes>
            <Route element={<Layout onLogout={logout} />}>
              <Route index element={<Architecture />} />
              <Route path="credits" element={<PendingWorkspace title="Carbon credits" />} />
              <Route path="emissions" element={<PendingWorkspace title="Emissions" />} />
              <Route path="audit" element={<PendingWorkspace title="Audit & evidence" />} />
              <Route path="esg" element={<PendingWorkspace title="ESG intelligence" />} />
              <Route path="regulatory" element={<PendingWorkspace title="Regulatory" />} />
              <Route path="security" element={<PendingWorkspace title="Security" />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>
          </Routes>
        )}
      </BrowserRouter>
    </QueryClientProvider>
  )
}
