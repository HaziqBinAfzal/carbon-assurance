import { api } from './api'
import { post } from './workflow'
import type { Evidence } from './workflow'
export async function upload(file: File) {
  if (!file.size || file.size > 5242880)
    throw Error('Choose a nonempty file up to 5 MiB.')
  const bytes = new Uint8Array(await file.arrayBuffer())
  let raw = ''
  for (let i = 0; i < bytes.length; i += 32768)
    raw += String.fromCharCode(...bytes.subarray(i, i + 32768))
  return post<Evidence>('/api/audit/evidence', {
    title: file.name.slice(0, 200),
    media_type: (file.type || 'application/octet-stream').slice(0, 100),
    content_base64: btoa(raw),
  })
}
export async function content(id: string) {
  const r = await api<{
    content_base64: string
    media_type: string
    sha256: string
  }>('/api/audit/evidence/' + encodeURIComponent(id) + '/content')
  return {
    ...r,
    bytes: Uint8Array.from(atob(r.content_base64), (c) => c.charCodeAt(0)),
  }
}
export async function pdfDocument(bytes: Uint8Array) {
  const uri = new URL('/pdfjs/pdf.min.mjs', window.location.origin).href
  const pdf = await import(/* @vite-ignore */ uri)
  pdf.GlobalWorkerOptions.workerSrc = '/pdfjs/pdf.worker.min.mjs'
  return pdf.getDocument({
    data: bytes.slice(),
    isEvalSupported: false,
    useWasm: false,
    enableXfa: false,
  }).promise
}
export async function extractText(id: string, title: string) {
  const r = await content(id)
  if (
    r.media_type === 'application/pdf' ||
    title.toLowerCase().endsWith('.pdf')
  ) {
    const doc = await pdfDocument(r.bytes)
    try {
      let text = ''
      for (
        let i = 1;
        i <= Math.min(80, doc.numPages) && text.length < 100000;
        i++
      ) {
        const page = await doc.getPage(i)
        const t = await page.getTextContent()
        text +=
          t.items
            .map(
              (v: { str?: string; hasEOL?: boolean }) =>
                (v.str ?? '') + (v.hasEOL ? '\n' : ' '),
            )
            .join('') + '\n'
      }
      return text.slice(0, 100000)
    } finally {
      await doc.destroy()
    }
  }
  if (r.media_type.startsWith('text/') || /\.(txt|csv|md|json)$/i.test(title))
    return new TextDecoder().decode(r.bytes).slice(0, 100000)
  throw Error('Text extraction supports PDF and text files only.')
}
export function download(bytes: Uint8Array, name: string) {
  const url = URL.createObjectURL(
    new Blob([bytes.slice().buffer], { type: 'application/octet-stream' }),
  )
  const a = document.createElement('a')
  a.href = url
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
