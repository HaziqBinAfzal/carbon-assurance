let token: string | null = null

export function setToken(value: string | null) {
  token = value
}

export async function api<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers)

  headers.set('Content-Type', 'application/json')

  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  const response = await fetch(path, {
    ...options,
    headers,
    cache: 'no-store',
  })

  if (response.status === 401) {
    token = null
    window.dispatchEvent(new Event('session-expired'))
  }

  if (!response.ok) {
    const error = await response.json().catch(() => ({}))

    throw new Error(
      typeof error.detail === 'string'
        ? error.detail
        : `Request failed (${response.status})`,
    )
  }

  if (response.status === 204) {
    return undefined as T
  }

  return response.json() as Promise<T>
}
