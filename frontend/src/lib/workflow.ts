import { api } from './api'

export type Obj = Record<string, unknown>
export type Evidence = { id: string; title: string; source: string; media_type: string; sha256: string; collected_at: string }
export type Measurement = { scope: string | number; kg_co2e: string | number; activity?: string; meter_id?: string; _time?: string; quantity?: string | number; unit?: string }
export type Report = { id: string; sha256: string; report: Obj }
export type FileResult = { evidence: Evidence; verification?: Obj; anchor?: Obj; notes: string[] }
export type Case = {
  files: FileResult[]; reference?: Evidence; referenceVerification?: Obj; referenceAnchor?: Obj;
  measurements: Measurement[]; reportText: string; analysis?: Obj; analysisKind?: string;
  reports: Report[]; notes: string[]; credit?: Obj; creditHistory?: Obj; duplicate?: Obj;
  scope3?: Obj; benchmark?: Obj; sources?: Obj[];
}
export const emptyCase = (): Case => ({ files: [], measurements: [], reportText: '', reports: [], notes: [] })
export const obj = (v: unknown): Obj => v && typeof v === 'object' && !Array.isArray(v) ? v as Obj : {}
export const arr = (v: unknown): Obj[] => Array.isArray(v) ? v.map(obj) : []
export const message = (e: unknown) => e instanceof Error ? e.message : String(e)
export const post = <T>(path: string, payload: unknown = {}) => api<T>(path, {method:'POST',body:JSON.stringify(payload)})
export const amount = (v: unknown) => typeof v === 'number' ? v : typeof v === 'string' && v.trim() ? Number(v) : NaN
export const fmt = (v: unknown) => Number.isFinite(amount(v)) ? amount(v).toLocaleString(undefined,{maximumFractionDigits:3}) : '—'
export function totals(rows: Measurement[]) {
  return [1,2,3].map(scope => { const selected=rows.filter(r=>Number(r.scope)===scope && Number.isFinite(amount(r.kg_co2e)) && amount(r.kg_co2e)>=0); return {scope,count:selected.length,kg:selected.reduce((n,r)=>n+amount(r.kg_co2e),0)} })
}
const encode = (bytes: Uint8Array) => {let s='';for(let i=0;i<bytes.length;i+=32768)s+=String.fromCharCode(...bytes.subarray(i,i+32768));return btoa(s)}
const decode = (s: string) => new TextDecoder().decode(Uint8Array.from(atob(s),c=>c.charCodeAt(0)))
async function extract(file: File, bytes: Uint8Array): Promise<{text:string;inputs:Obj;notes:string[]}> {
  const name=file.name.toLowerCase(), notes:string[]=[]
  if(name.endsWith('.pdf')){
    const modulePath='/pdfjs/pdf.min.mjs'
    const pdf=await import(/* @vite-ignore */ modulePath)
    pdf.GlobalWorkerOptions.workerSrc='/pdfjs/pdf.worker.min.mjs'
    const task=pdf.getDocument({data:bytes.slice(),isEvalSupported:false,useWasm:false,disableFontFace:true,enableXfa:false})
    const doc=await task.promise
    try {let text='';for(let i=1;i<=Math.min(80,doc.numPages);i++){const page=await doc.getPage(i);const t=await page.getTextContent();text+=t.items.map((x:{str?:string;hasEOL?:boolean})=>(x.str??'')+(x.hasEOL?'\n':' ')).join('')+'\n';if(text.length>=100000)break}
      if(!text.trim())notes.push('No extractable PDF text; scanned documents require OCR.')
      if(doc.numPages>80||text.length>=100000)notes.push('Extraction limited to 80 pages / 100,000 characters.')
      return {text:text.slice(0,100000),inputs:{},notes}
    } finally {await doc.destroy()}
  }
  const raw=new TextDecoder().decode(bytes)
  if(name.endsWith('.json')){const inputs=obj(JSON.parse(raw));return {text:typeof inputs.report_text==='string'?inputs.report_text.slice(0,100000):'',inputs,notes}}
  if(name.endsWith('.csv')) return {text:'',inputs:{},notes:['CSV preserved as source evidence. The current backend only calculates its inventory from MQTT/InfluxDB telemetry; CSV rows are not silently substituted.']}
  return {text:raw.slice(0,100000),inputs:{},notes}
}
const wait=(ms:number)=>new Promise<void>(r=>setTimeout(r,ms))
async function anchor(id:string, attempts=3):Promise<Obj|undefined>{for(let i=0;i<attempts;i++){try{return await post<Obj>('/api/audit/evidence/'+id+'/verify-blockchain')}catch{if(i<attempts-1)await wait(3000)}}}
export async function getReference():Promise<Evidence>{const list=await api<Evidence[]>('/api/audit/evidence');const existing=list.find(e=>e.source==='influxdb_collection');if(existing)return existing;return post<Evidence>('/api/audit/collect/emissions',{hours:24})}
export async function processEvidence(files:File[], progress:(s:string,c:Case)=>void):Promise<Case>{
 const c=emptyCase(), inputs:Obj={}
 if(!files.length||files.length>8||files.some(f=>f.size===0||f.size>5242880)||files.reduce((s,f)=>s+f.size,0)>25*1024*1024)throw Error('Choose 1–8 nonempty files, maximum 5 MB each and 25 MB total.')
 for(const file of files){
  progress('Registering '+file.name,c)
  const bytes=new Uint8Array(await file.arrayBuffer())
  try{
   const evidence=await post<Evidence>('/api/audit/evidence',{title:file.name.slice(0,200),media_type:file.type||'application/octet-stream',content_base64:encode(bytes)})
   const item:FileResult={evidence,notes:[]};c.files.push(item)
   try{item.verification=await post<Obj>('/api/audit/evidence/'+evidence.id+'/verify')}catch(e){item.notes.push('Integrity check: '+message(e))}
   try{const x=await extract(file,bytes);c.reportText=(c.reportText+'\n'+x.text).slice(0,100000);Object.assign(inputs,x.inputs);item.notes.push(...x.notes)}catch(e){item.notes.push('Extraction unavailable: '+message(e))}
  }catch(e){c.notes.push(file.name+': '+message(e))}
 }
 if(!c.files.length)throw Error(c.notes.join('; ')||'No files registered')
 progress('Reading latest recorded emissions reference',c)
 try{
  if(typeof inputs.reference_evidence_id==='string'){const list=await api<Evidence[]>('/api/audit/evidence');c.reference=list.find(x=>x.id===inputs.reference_evidence_id&&x.source==='influxdb_collection');if(!c.reference)throw Error('Requested reference is not available telemetry evidence')}
  else c.reference=await getReference()
  const id=c.reference.id
  c.referenceVerification=await post<Obj>('/api/audit/evidence/'+id+'/verify')
  if(c.referenceVerification.integrity_verified!==true)throw Error('Reference digest mismatch')
  const raw=await api<{content_base64:string}>('/api/audit/evidence/'+id+'/content')
  const reference=JSON.parse(decode(raw.content_base64));c.measurements=Array.isArray(reference.measurements)?reference.measurements:[]
  c.notes.push('Reference uses selected stored telemetry; organization and period alignment with uploaded claims are not established.')
  progress('Checking ledger anchor and preparing reports',c)
  c.referenceAnchor=await anchor(id)
  if(!c.referenceAnchor||c.referenceAnchor.integrity_verified!==true)c.notes.push('Reference blockchain verification unavailable or not confirmed.')
  if(c.reportText.trim()){
   try{
    if(c.referenceAnchor?.integrity_verified===true){const payload:Obj={evidence_id:id,report_text:c.reportText.trim()};if(inputs.scope3)payload.scope3=inputs.scope3;if(inputs.benchmark)payload.benchmark=inputs.benchmark;c.analysis=await post<Obj>('/api/intelligence/analyses',payload);c.analysisKind='Persistent evidence-backed analysis'}
    else {c.analysis=await post<Obj>('/api/esg/claims/analyze',{evidence_id:id,report_text:c.reportText.trim()});c.analysisKind='Provisional claims screening · anchor not confirmed'}
   }catch(e){c.notes.push('ESG analysis: '+message(e))}
  }else c.notes.push('No supported report text extracted; claim analysis not performed.')
  for(const framework of ['GHG_PROTOCOL','TCFD'])try{c.reports.push(await post<Report>('/api/regulatory/reports',{framework,evidence_id:id}))}catch(e){c.notes.push(framework+' report: '+message(e))}
 }catch(e){c.notes.push('Reference workflow: '+message(e))}
 progress('Checking source anchors and optional credit',c)
 for(const f of c.files){f.anchor=await anchor(f.evidence.id,1);if(!f.anchor)f.notes.push('Ledger anchor not confirmed; use Audit refresh after worker completes.')}
 if(typeof inputs.credit_id==='string'&&/^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/.test(inputs.credit_id)){
  try{const id=encodeURIComponent(inputs.credit_id);c.credit=await api<Obj>('/api/blockchain/credits/'+id);c.creditHistory=await api<Obj>('/api/blockchain/credits/'+id+'/history');if(c.credit.unit)c.duplicate=await post<Obj>('/api/blockchain/duplicates/check',c.credit.unit)}catch(e){c.notes.push('Credit lookup: '+message(e))}
 }
 // Optional model and benchmark inputs are evaluated separately if persistent analysis did not return them.
 const result=obj(c.analysis?.results)
 if(result.scope3_estimation)c.scope3=obj(result.scope3_estimation)
 else if(inputs.scope3)try{c.scope3=await post<Obj>('/api/intelligence/scope3/estimate',inputs.scope3)}catch(e){c.notes.push('Scope 3: '+message(e))}
 if(result.peer_benchmark)c.benchmark=obj(result.peer_benchmark)
 else if(inputs.benchmark)try{c.benchmark=await post<Obj>('/api/esg/benchmark',inputs.benchmark)}catch(e){c.notes.push('Benchmark: '+message(e))}
 try{c.sources=await api<Obj[]>('/api/regulatory/sources')}catch(e){c.notes.push('Regulatory sources: '+message(e))}
 progress('Complete · review available results',c)
 return c
}
