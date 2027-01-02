// Isolated UI contract fixtures only. Never contacts a live backend.
import { chromium } from '@playwright/test'
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { existsSync } from 'node:fs'
const server = spawn(
  process.execPath,
  [
    'node_modules/vite/bin/vite.js',
    '--host',
    '127.0.0.1',
    '--port',
    '18089',
    '--strictPort',
  ],
  { stdio: 'ignore' },
)
let browser
try {
  for (let i = 0; i < 100; i++) {
    try {
      if ((await fetch('http://127.0.0.1:18089')).ok) break
    } catch {}
    await new Promise((r) => setTimeout(r, 150))
  }
  browser = await chromium.launch({
    headless: true,
    executablePath:
      process.env.CHROME_BIN ||
      (existsSync('/usr/lib/chromium/chromium')
        ? '/usr/bin/chromium'
        : undefined),
    args: ['--no-sandbox'],
  })
  const page = await browser.newPage({
    viewport: { width: 1440, height: 900 },
    acceptDownloads: true,
  })
  const errors = [],
    unexpected = []
  page.on('pageerror', (e) => errors.push(e.message))
  let role = 'administrator',
    expired = false,
    uploads = 0,
    analyses = 0
  const id = '11111111-1111-4111-8111-111111111111',
    fid = '22222222-2222-4222-8222-222222222222'
  const ev = {
    id,
    title: 'Fixture telemetry',
    source: 'influxdb_collection',
    media_type: 'application/json',
    collected_at: '2027-01-02',
    sha256: 'a'.repeat(64),
  }
  const file = {
    id: fid,
    title: 'fixture.txt',
    source: 'manual_upload',
    media_type: 'text/plain',
    sha256: 'b'.repeat(64),
    collected_at: '2027-01-02',
  }
  const report = {
    id,
    framework: 'GHG_PROTOCOL',
    report_sha256: 'c'.repeat(64),
    integrity_verified: true,
    report: { scope_1_kg_co2e: 500, limitations: ['Test fixture only'] },
  }
  await page.route('**/*', async (route) => {
    const req = route.request(),
      u = new URL(req.url())
    if (u.origin !== 'http://127.0.0.1:18089') {
      unexpected.push(u.origin)
      return route.abort()
    }
    const p = u.pathname
    if (!p.startsWith('/api/') && !['/ready', '/health'].includes(p))
      return route.continue()
    let data,
      status = 200
    if (p === '/api/auth/login') {
      data = { access_token: 'fixture-token' }
    } else if (p === '/ready') {
      data = { status: 'ready' }
    } else if (
      req.headers().authorization !== 'Bearer fixture-token' ||
      expired
    ) {
      status = 401
      data = { detail: 'Expired fixture session' }
    } else if (p === '/api/auth/me')
      data = {
        id,
        email: 'fixture@example.test',
        full_name: 'Fixture Account',
        role,
      }
    else if (p === '/api/auth/logout') data = { status: 'logged_out' }
    else if (p === '/api/audit/evidence' && req.method() === 'POST') {
      uploads++
      assert.equal(
        req.postDataJSON().content_base64,
        Buffer.from('fixture disclosure').toString('base64'),
      )
      data = file
      status = 201
    } else if (p === '/api/audit/evidence') data = uploads ? [ev, file] : [ev]
    else if (p === '/api/audit/evidence/' + fid + '/content')
      data = {
        content_base64: Buffer.from('fixture disclosure').toString('base64'),
        media_type: 'text/plain',
        sha256: file.sha256,
      }
    else if (p.endsWith('/verify')) data = { integrity_verified: true }
    else if (p.endsWith('/history')) data = []
    else if (p === '/api/intelligence/analyses' && req.method() === 'POST') {
      analyses++
      assert.equal(req.postDataJSON().evidence_id, id)
      data = {
        id,
        results: {
          nlp_claim_analysis: {
            claims_extracted: 0,
            claims: [],
            assessment_status: 'screened',
            review_required: false,
          },
        },
      }
    } else if (p === '/api/intelligence/analyses') data = []
    else if (p === '/api/emissions/summary')
      data = {
        total_kg_co2e: 500,
        scope_1_kg_co2e: 300,
        scope_2_kg_co2e: 200,
        measurement_count: 2,
      }
    else if (p === '/api/emissions/measurements')
      data = { measurements: [{ scope: 1, kg_co2e: 300, _time: '2027-01-02' }] }
    else if (p === '/api/intelligence/health')
      data = { model_integrity_verified: true }
    else if (p === '/api/administration/identity-summary')
      data = { users_by_role: [], active_sessions: 1 }
    else if (p === '/api/architecture/runtime') data = {}
    else if (p === '/api/architecture')
      data = {
        kind: 'fixture',
        observed_at: '2027-01-02',
        nodes: [
          {
            id: 'api',
            label: 'Fixture backend',
            category: 'Application',
            observation: { status: 'probe_passed', detail: 'Fixture only' },
          },
        ],
        edges: [],
        execution_tracing_enabled: false,
      }
    else if (p === '/api/regulatory/reports' && req.method() === 'POST') {
      assert.equal(req.postDataJSON().framework, 'GHG_PROTOCOL')
      data = { id, report: report.report, sha256: report.report_sha256 }
      status = 201
    } else if (p === '/api/regulatory/reports') data = [report]
    else if (p === '/api/regulatory/reports/' + id) data = report
    else if (p === '/api/blockchain/transactions/identity')
      data = { signing_enabled: false, identity: null }
    else if (
      [
        '/api/blockchain/transactions',
        '/api/regulatory/sources',
        '/api/automation/jobs',
        '/api/automation/runs',
        '/api/regulatory/submissions',
      ].includes(p)
    )
      data = []
    else {
      unexpected.push(p)
      status = 404
      data = { detail: 'Unexpected fixture endpoint' }
    }
    await route.fulfill({ status, json: data })
  })
  async function signIn() {
    await page.getByLabel('Email address').fill('fixture@example.test')
    await page.getByLabel('Password').fill('fixture-only')
    await page.getByRole('button', { name: 'Access workspace' }).click()
  }
  await page.goto('http://127.0.0.1:18089')
  await signIn()
  await page
    .getByRole('heading', { name: 'Environmental intelligence, in motion.' })
    .waitFor()
  assert.ok(await page.locator('canvas.neural-canvas').isVisible())
  console.log('PASS Login and animated home')
  if (process.env.CARBON_SCREENSHOT)
    await page.screenshot({
      path: process.env.CARBON_SCREENSHOT,
      fullPage: true,
    })
  await page.reload()
  await page
    .getByRole('heading', { name: 'Environmental intelligence, in motion.' })
    .waitFor()
  console.log('PASS Session restoration')
  await page.getByRole('link', { name: 'Upload evidence', exact: true }).click()
  await page.locator('input[type=file]').setInputFiles({
    name: 'fixture.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from('fixture disclosure'),
  })
  await page.getByRole('button', { name: 'Verify SHA-256' }).click()
  await page.getByText('Integrity verified', { exact: true }).waitFor()
  assert.equal(uploads, 1)
  console.log('PASS Upload and integrity UI')
  await page
    .getByRole('link', { name: 'Qwen intelligence', exact: true })
    .click()
  await page.getByLabel('Recorded telemetry reference').selectOption(id)
  await page.getByLabel('Disclosure evidence (optional)').selectOption(fid)
  await page.waitForFunction(
    () => document.querySelector('textarea')?.value === 'fixture disclosure',
  )
  console.log('PASS Original disclosure text extraction')
  await page.getByLabel('Report text').fill('Scope 1 emissions: 300 kgCO2e.')
  await page.getByRole('button', { name: 'Run analysis' }).click()
  await page
    .getByRole('heading', { name: 'Persistent evidence-backed analysis' })
    .waitFor()
  assert.equal(analyses, 1)
  console.log('PASS Analysis request and result')
  await page.getByRole('link', { name: 'Emissions', exact: true }).click()
  await page.getByRole('button', { name: 'Scope 3', exact: true }).click()
  await page
    .getByText('Scope 3 estimates are separate', { exact: false })
    .waitFor()
  await page.getByRole('link', { name: 'Carbon registry', exact: true }).click()
  await page.getByRole('heading', { name: 'Carbon credit registry' }).waitFor()
  await page.getByRole('link', { name: 'Compliance', exact: true }).click()
  await page.getByRole('heading', { name: 'Regulatory compliance' }).waitFor()
  await page
    .getByRole('link', { name: 'Reporting studio', exact: true })
    .click()
  await page.getByLabel('Recorded telemetry evidence').selectOption(id)
  await page.getByRole('button', { name: 'Generate report' }).click()
  await page.getByRole('heading', { name: 'GHG PROTOCOL' }).waitFor()
  await page.getByRole('button', { name: 'Preview PDF pages' }).click()
  await page.getByText(/Page 1 \/ [1-9]/).waitFor()
  await page.waitForFunction(() => {
    const c = document.querySelector('.ca-preview canvas')
    if (!c || !c.width || !c.height) return false
    const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data
    for (let i = 0; i < d.length; i += 4)
      if (d[i + 3] && d[i] < 150 && d[i + 1] < 150 && d[i + 2] < 150)
        return true
    return false
  })
  console.log('PASS PDF page preview rendered to canvas')
  const dl = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Download PDF' }).click()
  const download = await dl
  assert.ok(download.suggestedFilename().endsWith('.pdf'))
  const stream = await download.createReadStream()
  const chunks = []
  for await (const c of stream) chunks.push(c)
  assert.equal(Buffer.concat(chunks).subarray(0, 4).toString(), '%PDF')
  console.log('PASS Regulatory report and real PDF download')
  await page.getByRole('link', { name: 'Architecture', exact: true }).click()
  await page.getByRole('button', { name: 'Workflows', exact: true }).click()
  await page.getByRole('button', { name: 'Next', exact: true }).click()
  await page.getByRole('heading', { name: 'Collect telemetry' }).waitFor()
  console.log('PASS All eight workspaces and workflow navigation')
  await page.getByRole('button', { name: 'Sign out' }).click()
  role = 'auditor'
  await signIn()
  await page
    .getByText('This workspace is not authorized for your account.')
    .waitFor()
  assert.equal(
    await page
      .getByRole('link', { name: 'Upload evidence', exact: true })
      .count(),
    0,
  )
  await page.goto('http://127.0.0.1:18089/esg')
  await page
    .getByText('This workspace is not authorized for your account.')
    .waitFor()
  console.log('PASS Role-aware navigation and route guard')
  expired = true
  await page.reload()
  await page.getByRole('heading', { name: 'Sign in' }).waitFor()
  console.log('PASS Expired session cleared')
  assert.deepEqual(unexpected, [])
  assert.deepEqual(errors, [])
  console.log('PASS Browser console and endpoint checks')
} finally {
  await browser?.close()
  server.kill()
}
