
export type IntelligenceAnalysis = {
  pipeline_version: string
  workflow: string
  status: string
  verification_result_sha256: string
  assessment: {
    status: string
    counts: Record<string, number>
    controls: {
      control_id: string
      name: string
      status: string
      detail: string
      corrective_action?: string
    }[]
  }
  intelligence: {
    status: string
    model: string | null
    analysis: string
    recommended_actions?: {
      id: string
      text: string
    }[]
    standards_interpretation?: {
      status: string
      analysis: string
      citations: {
        passage_id: string
        source_id: string
        source_url: string
        document_version: string
        section: string
        review_status: string
      }[]
    }
  }
  legal_compliance: string
  independent_assurance: string
  human_review_required: boolean
}

export type AnalysisResponse = {
  session_id: string
  run_id: string
  status: string
  intelligence: IntelligenceAnalysis | null
}

export type User = {
  username: string
  display_name: string
  role: string
}

export type Session = {
  id: string
  title: string
  updated_at: string
}

export type TraceEvent = {
  stage: string
  status: string
  duration_ms: number
  result: unknown
}

export type VerificationResult = {
  workflow: string
  status: string
  execution_trace: TraceEvent[]
  [key: string]: unknown
}

export type Run = {
  id: string
  workflow: string
  status: string
  result: VerificationResult
}

export type SessionDetails = Session & {
  messages: {
    id: string
    role: string
    content: string
  }[]
  runs: Run[]
}

export type Plan = {
  decision: string
  reason: string
  execution_authorized: boolean
  plan: {
    intent: string
    model: string
    duration_ms: number
  }
  confirmation?: {
    confirmation_token: string
    workflow: string
    expires_at: string
    evidence_sha256: string
    evidence_size: number
  }
}

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch(path, {
    ...options,
    credentials: 'same-origin',
    cache: 'no-store',
  })

  const body = await response.json().catch(() => null)

  if (!response.ok) {
    throw new ApiError(
      response.status,
      typeof body?.detail === 'string'
        ? body.detail
        : `Request failed (${response.status})`,
    )
  }

  return body as T
}

const base = '/api/intelligence/sessions'

function evidenceHeaders(
  instruction: string,
  file: File,
): Record<string, string> {
  if (!instruction.trim() || instruction.length > 4000) {
    throw new Error('Enter a valid verification instruction.')
  }

  if (!file.name.toLowerCase().endsWith('.csv')) {
    throw new Error('Only CSV evidence is currently supported.')
  }

  if (file.size === 0 || file.size > 1048576) {
    throw new Error('Evidence must be between 1 byte and 1 MiB.')
  }

  if (
    !/^[\x20-\x7E]+$/.test(instruction) ||
    !/^[\x20-\x7E]+$/.test(file.name)
  ) {
    throw new Error('Use plain ASCII instructions and filenames.')
  }

  return {
    'Content-Type': 'text/csv',
    'X-Veridian-Instruction': instruction,
    'X-Veridian-Filename': file.name,
  }
}

export const api = {
  analysis: (sessionId: string, runId: string) =>
    request<AnalysisResponse>(
      `${base}/${sessionId}/runs/${runId}/analysis`
    ),

  generateAnalysis: (sessionId: string, runId: string) =>
    request<AnalysisResponse>(
      `${base}/${sessionId}/runs/${runId}/analysis`,
      { method: 'POST' }
    ),


  regulatorySources: () =>
    request<{
      register_version: string
      sources: Record<string, unknown>[]
      legal_review_required: boolean
    }>('/api/compliance/sources'),

  compliance: (period: string) =>
    request<Record<string, unknown>>(
      `/api/periods/${encodeURIComponent(period)}/compliance`
    ),

  generateReport: (period: string) =>
    request<Record<string, unknown>>(
      `/api/periods/${encodeURIComponent(period)}/reports/generate`,
      { method: 'POST' }
    ),

  archivedReports: (period: string) =>
    request<unknown>(
      `/api/periods/${encodeURIComponent(period)}/reports`
    ),

  me: () => request<User>('/api/auth/me'),

  login: (username: string, password: string) =>
    request<User>('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    }),

  logout: () =>
    request('/api/auth/logout', { method: 'POST' }),

  sessions: () =>
    request<{ sessions: Session[] }>(base),

  createSession: (title: string) =>
    request<Session>(base, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title }),
    }),

  session: (id: string) =>
    request<SessionDetails>(`${base}/${id}`),

  chat: (id: string, message: string) =>
    request<{session_id:string; answer:string; advisory:boolean; execution_authorized:boolean; record_id:string|null}>(`${base}/${id}/chat`, {
      method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({message}),
    }),

  plan: (
    id: string,
    instruction: string,
    file: File,
    workflow: string,
  ) =>
    request<Plan>(`${base}/${id}/plan`, {
      method: 'POST',
      headers: {
        ...evidenceHeaders(instruction, file),
        'X-Veridian-Workflow': workflow,
      },
      body: file,
    }),

  execute: (
    id: string,
    instruction: string,
    file: File,
    token: string,
  ) =>
    request<{
      session_id: string
      run_id: string
      evidence_id: string
      result: VerificationResult
    }>(`${base}/${id}/execute`, {
      method: 'POST',
      headers: {
        ...evidenceHeaders(instruction, file),
        'X-Veridian-Confirmation': token,
      },
      body: file,
    }),
}
