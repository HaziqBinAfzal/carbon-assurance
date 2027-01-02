import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { api, setToken, hasToken } from './lib/api'
import { Session } from './lib/session'
import type { Profile } from './lib/session'
import Login from './pages/Login'
import Layout from './components/Layout'
import Home from './pages/Home'
import Intelligence from './pages/Intelligence'
import Inventory from './pages/Inventory'
import Registry from './pages/Registry'
import Evidence from './pages/Evidence'
import Compliance from './pages/Compliance'
import Reporting from './pages/Reporting'
import ArchitectureHub from './pages/ArchitectureHub'
import { Notice } from './components/UI'
import './rebuild.css'
const client = new QueryClient()
export default function App() {
  const [profile, setProfile] = useState<Profile | null>(null),
    [loading, setLoading] = useState(hasToken),
    [error, setError] = useState('')
  async function session() {
    setLoading(true)
    setError('')
    try {
      setProfile(await api<Profile>('/api/auth/me'))
    } catch (e) {
      setToken(null)
      setProfile(null)
      setError(e instanceof Error ? e.message : 'Session validation failed')
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => {
    const expired = () => {
      setProfile(null)
      client.clear()
    }
    window.addEventListener('session-expired', expired)
    if (hasToken()) void session()
    return () => window.removeEventListener('session-expired', expired)
  }, [])
  async function logout() {
    try {
      await api('/api/auth/logout', { method: 'POST', body: '{}' })
    } catch {
      setError('Server sign-out could not be confirmed; local session cleared.')
    } finally {
      setToken(null)
      setProfile(null)
      client.clear()
    }
  }
  function guard(child: ReactNode, roles = ['administrator']) {
    return profile && roles.includes(profile.role) ? (
      child
    ) : (
      <div className="ca-workspace">
        <Notice error>
          This workspace is not authorized for your account.
        </Notice>
      </div>
    )
  }
  return (
    <QueryClientProvider client={client}>
      <BrowserRouter>
        <Session.Provider value={profile}>
          {loading ? (
            <div className="ca-loading">Validating session…</div>
          ) : !profile ? (
            <>
              {error && <Notice error>{error}</Notice>}
              <Login onLogin={() => void session()} />
            </>
          ) : (
            <Routes>
              <Route element={<Layout onLogout={() => void logout()} />}>
                <Route index element={<Home />} />
                <Route path="esg" element={guard(<Intelligence />)} />
                <Route path="emissions" element={guard(<Inventory />)} />
                <Route
                  path="credits"
                  element={guard(<Registry />, ['administrator', 'operator'])}
                />
                <Route
                  path="evidence"
                  element={guard(<Evidence />, ['administrator', 'auditor'])}
                />
                <Route path="regulatory" element={guard(<Compliance />)} />
                <Route path="reports" element={guard(<Reporting />)} />
                <Route
                  path="architecture"
                  element={guard(<ArchitectureHub />)}
                />
                <Route
                  path="audit"
                  element={<Navigate to="/evidence" replace />}
                />
                <Route
                  path="security"
                  element={<Navigate to="/architecture" replace />}
                />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Route>
            </Routes>
          )}
        </Session.Provider>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
