import {useState} from 'react'
import ReadableEvidence from './ReadableEvidence'
import './ExamRequirements.css'

type Action = {label:string; path:string; method?:'POST'; fields?:string[]; fixed?:Record<string,string>; roles?:string[]}
type Objective = {name:string; actions?:Action[]; workflows?:string[]; audit?:boolean; note?:string}
const get=(label:string,path:string):Action=>({label,path})
const post=(label:string,path:string,fields:string[]=[],fixed:Record<string,string>={},roles?:string[]):Action=>({label,path,method:'POST',fields,fixed,roles})
const ledger='/api/blockchain'
const period='/api/periods/{period}'
const tx=(label:string,operation:string,fields:string[],fixed:Record<string,string>={},roles=['sustainability'])=>post(label,ledger+'/transactions',fields,{operation,...fixed},roles)
const groups:{name:string; objectives:Objective[]}[]=[
{name:'Blockchain-Based Carbon Credit Verification and Tracking',objectives:[
{name:'Deploy immutable ledger systems for carbon credit issuance, transfer, and retirement tracking',actions:[get('Registry 1 credits',ledger+'/credits?registry=org1'),get('Registry 2 credits',ledger+'/credits?registry=org2'),get('Transaction receipts',ledger+'/transactions'),get('Credit history',ledger+'/credits/{creditId}/history'),tx('Issue credit','issue',['creditId','projectId','quantityKg','vintage','evidenceHash']),tx('Transfer credit','transfer',['creditId'],{destinationMSP:'Org2MSP'}),tx('Retire credit','retire',['creditId','reason'])]},
{name:'Implement smart contracts automating carbon credit validation against verification standards',actions:[get('Smart contract policy',ledger+'/policy'),tx('Approve verification','approve',['projectId','quantityKg','vintage','evidenceHash'],{issuerMSP:'Org1MSP'},['verifier'])],workflows:['carbon-credit'],note:'Contract policy is not independent standards certification.'},
{name:'Configure automated double-counting prevention across multiple carbon registries',actions:[get('Registry summary',ledger+'/summary'),get('Origin allocation',ledger+'/origins/{projectId}/{vintage}')],workflows:['carbon-credit'],note:'Local Fabric registry demonstration; external registry interoperability is not established.'}]},
{name:'Automated Emissions Data Collection and Validation',objectives:[
{name:'Deploy IoT integration for automated Scope 1 and Scope 2 emissions data collection',actions:[get('Collected meter telemetry','/api/control-center/overview'),get('Period telemetry',period+'/telemetry')],workflows:['gas','electricity'],note:'Simulated industrial meters; readings are retrieved from the running collection system.'},
{name:'Implement machine learning models for Scope 3 emissions estimation and validation',actions:[get('Recorded freight estimates',period+'/freight-estimates')],workflows:['freight'],note:'Synthetic model training; real-world accuracy not established.'},
{name:'Configure automated anomaly detection for emissions reporting inconsistencies',actions:[get('Recorded anomalies',period+'/anomalies'),get('Collection alerts','/api/control-center/overview')]}]},
{name:'Third-Party Audit Integration and Verification Automation',objectives:[
{name:'Deploy secure data sharing platforms for third-party carbon auditors and verification bodies',audit:true},
{name:'Implement automated evidence collection reducing manual audit preparation burden',actions:[get('Evidence snapshots',period+'/evidence'),post('Collect evidence',period+'/evidence',[],{},['sustainability','verifier'])],audit:true},
{name:'Configure cryptographic proof generation for auditor verification of underlying data integrity',actions:[get('Audit public key','/api/audit/public-key')],workflows:['assurance'],audit:true}]},
{name:'AI-Driven ESG Data Analytics and Greenwashing Detection',objectives:[
{name:'Deploy machine learning models for detecting inconsistencies in corporate ESG claims',actions:[get('ESG assessments',period+'/esg-assessments')],workflows:['greenwashing']},
{name:'Implement automated comparison of reported metrics against industry benchmarks and peer data',actions:[get('Benchmark comparisons',period+'/benchmarks')],workflows:['greenwashing'],note:'Inspect returned benchmark provenance; independent peer-data validation is not implied.'},
{name:'Configure natural language processing for analyzing sustainability report claims against verified data',actions:[get('Recorded NLP reports',period+'/nlp-reports'),post('Analyze report',period+'/nlp-reports',['title','baseline_period_id','text'],{},['sustainability'])],workflows:['greenwashing']}]},
{name:'DevSecOps for Carbon Accounting Platform Development',objectives:[
{name:'Deploy secure development practices for carbon accounting software and blockchain smart contracts',workflows:['quality'],actions:[get('API readiness','/ready'),get('Blockchain status',ledger+'/status')]},
{name:'Implement automated testing for emissions calculation logic and regulatory compliance rules',workflows:['quality'],note:'Inspect the recorded quality gate; this does not start a new test run.'},
{name:'Configure CI/CD security integration for platform updates affecting financial-grade reporting',workflows:['quality'],note:'Recorded quality evidence and GitHub Actions history are separate from live execution.'}]},
{name:'Regulatory Compliance and Climate Disclosure Automation',objectives:[
{name:'Deploy automated compliance monitoring for SEC climate disclosure rules and EU CSRD requirements',actions:[get('Regulatory source register','/api/compliance/sources'),get('Period readiness',period+'/compliance')],workflows:['compliance'],note:'Source changes are not automatically legal changes.'},
{name:'Implement automated report generation aligned with TCFD and GHG Protocol standards',actions:[post('Generate disclosure',period+'/reports/generate'),post('Archive disclosure',period+'/reports/archive',[],{},['sustainability','verifier']),get('Archived reports',period+'/reports')],note:'Draft reporting; legal compliance and independent assurance are not established.'},
{name:'Configure audit trail management for regulatory submissions and stakeholder transparency',actions:[post('Prepare simulated submission',period+'/submissions',['report_id','destination'],{},['sustainability']),get('Submission history',period+'/submissions/{submission_id}'),post('Advance simulated submission',period+'/submissions/{submission_id}/actions',['action'],{},['sustainability','verifier'])],note:'Simulation only; no real regulatory filing.'}]}]
const labels:Record<string,string>={creditId:'Credit ID',projectId:'Project ID',quantityKg:'Quantity (kg)',vintage:'Vintage year',evidenceHash:'Evidence SHA-256',baseline_period_id:'Baseline period (YYYY-MM)',submission_id:'Submission ID',report_id:'Archived report ID',destination:'Destination',action:'Submission action'}
function ActionControl({action,periodId,role}:{action:Action;periodId:string;role:string}){
 const [values,setValues]=useState<Record<string,string>>({})
 const [busy,setBusy]=useState(false)
 const [output,setOutput]=useState<unknown>(null)
 const [error,setError]=useState('')
 const [receiptId,setReceiptId]=useState('')
 const fields=[...new Set([...Array.from(action.path.matchAll(/\{(\w+)\}/g),m=>m[1]).filter(k=>k!=='period'),...(action.fields??[])])]
 const allowed=!action.roles||action.roles.includes(role)
 async function run(){
  if(busy||!allowed)return
  if(action.method==='POST'&&!window.confirm(`${action.label}: execute this backend operation?`))return
  setBusy(true);setError('');setOutput(null)
  try{
   const path=action.path.replace(/\{(\w+)\}/g,(_,key:string)=>encodeURIComponent(key==='period'?periodId:values[key]??''))
   const body:Record<string,unknown>={...action.fixed}
   for(const key of action.fields??[])body[key]=['quantityKg','vintage'].includes(key)?Number(values[key]):values[key]
   if(action.fixed?.operation){body.request_id=crypto.randomUUID();setReceiptId(String(body.request_id))}
   const response=await fetch(path,{credentials:'same-origin',cache:'no-store',method:action.method??'GET',...(action.method==='POST'&&{headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})})
   const data:unknown=await response.json();setOutput(data)
   if(!response.ok)setError(`Backend returned HTTP ${response.status}. Inspect response below.`)
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 return <details className="exam-action"><summary>{action.label}</summary><form onSubmit={e=>{e.preventDefault();void run()}}>
 {fields.map(key=><label key={key}>{labels[key]??key}{key==='text'?<textarea required value={values[key]??''} onChange={e=>setValues(v=>({...v,[key]:e.target.value}))}/>:<input required value={values[key]??''} onChange={e=>setValues(v=>({...v,[key]:e.target.value}))}/>}</label>)}
 <button className="primary" disabled={busy||!allowed||(action.path.includes('{period}')&&!periodId)}>{busy?'Requesting…':action.label}</button>
 {!allowed&&<p>Not permitted for your role.</p>}{error&&<p className="error" role="alert">{error}</p>}{receiptId&&<p>Request ID: {receiptId}. Check transaction receipts before repeating an uncertain operation.</p>}{output!==null&&<ReadableEvidence value={output}/>}
 </form></details>
}
export default function ExamRequirements({role,openWorkflow,openAudit}:{role:string;openWorkflow:(id:string)=>void;openAudit:()=>void}){
 const [periodId,setPeriodId]=useState('')
 return <section className="verification-records records-refined exam-requirements"><header className="records-heading"><h1>Examination requirements</h1><p>Six domains · 18 original objectives. Results come from existing backend services; access does not establish full conformity.</p></header><label className="exam-period">Reporting period <input type="month" value={periodId} onChange={e=>setPeriodId(e.target.value)}/></label><ActionControl action={get('Available reporting periods','/api/periods')} periodId={periodId} role={role}/>
 {groups.map((group,i)=><details className="records-card exam-group" key={group.name}><summary><h2>{i+1}. {group.name}</h2></summary>{group.objectives.map((objective,j)=><section className="exam-objective" key={objective.name}><h3>{i*3+j+1}. {objective.name}</h3>{objective.note&&<p>{objective.note}</p>}{objective.workflows?.map(id=><button key={id} onClick={()=>openWorkflow(id)}>Open {id.replaceAll('-',' ')} verification →</button>)}{objective.audit&&<button onClick={openAudit}>Open auditor workspace →</button>}{objective.actions?.map(action=><ActionControl key={action.label+periodId} action={action} periodId={periodId} role={role}/>)}{i===4&&j===2&&<p><a href="https://github.com/HaziqBinAfzal/carbon-assurance/actions" target="_blank" rel="noreferrer">Open GitHub Actions execution history</a></p>}</section>)}</details>)}
 </section>
}
