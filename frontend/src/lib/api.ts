const KEY = 'carbon-assurance.session.v1'
let token: string | null = null
try {
  token = sessionStorage.getItem(KEY)
} catch {
  /* storage unavailable */
}
export const hasToken = () => Boolean(token)
export function setToken(value: string | null) {
  token = value
  try {
    if (value) sessionStorage.setItem(KEY, value)
    else sessionStorage.removeItem(KEY)
  } catch {
    /* memory only */
  }
}
export async function api<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  if (!/^\/(api\/|health$|ready$)/.test(path))
    throw Error('Invalid application endpoint')
  const headers = new Headers(options.headers)
  headers.set('Content-Type', 'application/json')
  if (token) headers.set('Authorization', 'Bearer ' + token)
  const response = await fetch(path, {
    ...options,
    headers,
    cache: 'no-store',
    redirect: 'error',
  })
  if (response.status === 401 && path !== '/api/auth/login') {
    setToken(null)
    window.dispatchEvent(new Event('session-expired'))
  }
  if (!response.ok) {
    const error = await response.json().catch(() => ({}))
    throw Error(
      typeof error.detail === 'string'
        ? error.detail
        : 'Request failed (' + response.status + ')',
    )
  }
  return response.status === 204
    ? (undefined as T)
    : (response.json() as Promise<T>)
}
