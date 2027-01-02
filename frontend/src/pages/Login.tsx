import { useState } from 'react'
import type { FormEvent } from 'react'
import { Leaf, ArrowRight, ShieldCheck } from 'lucide-react'
import { api, setToken } from '../lib/api'

export default function Login({
  onLogin,
}: {
  onLogin: () => void
}) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')

    try {
      const result = await api<{ access_token: string }>(
        '/api/auth/login',
        {
          method: 'POST',
          body: JSON.stringify({ email, password }),
        },
      )

      setToken(result.access_token)
      setPassword('')
      onLogin()
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Sign-in failed',
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="login-layout">
      <section className="login-brand">
        <div className="brand">
          <Leaf size={30} />
          Carbon Assurance
        </div>

        <div>
          <span className="eyebrow">CLIMATE ACCOUNTABILITY</span>
          <h1>From emissions evidence to accountable decisions.</h1>
          <p>
            Carbon credit verification, emissions intelligence,
            evidence assurance and sustainability reporting.
          </p>
        </div>

        <div className="login-note">
          <ShieldCheck size={20} />
          Authorized access only
        </div>
      </section>

      <section className="login-form-area">
        <form className="login-form" onSubmit={submit}>
          <span className="eyebrow">SECURE WORKSPACE</span>
          <h2>Sign in</h2>
          <p>Enter your authorized account credentials.</p>

          <label>
            Email address
            <input
              type="email"
              autoComplete="username"
              value={email}
              onChange={e => setEmail(e.target.value)}
              required
            />
          </label>

          <label>
            Password
            <input
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={e => setPassword(e.target.value)}
              required
            />
          </label>

          {error && <div role="alert" className="error">{error}</div>}

          <button className="primary" disabled={busy}>
            {busy ? 'Signing in…' : 'Access workspace'}
            <ArrowRight size={17} />
          </button>
        </form>
      </section>
    </main>
  )
}
