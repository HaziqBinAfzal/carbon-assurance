import {useState} from 'react'
import './ExamRequirements.css'
const technologies = [
 ['Blockchain: Hyperledger Fabric for carbon credit tracking','Go chaincode, Fabric peers and gateway','app/services/blockchain/','Credit lifecycle and registry inspection'],
 ['IoT: MQTT, InfluxDB for emissions data collection','Simulated meters → MQTT → ingestion → InfluxDB and PostgreSQL','app/services/telemetry/','Scope 1 and Scope 2 readings'],
 ['ML/Analytics: TensorFlow, NLP models for ESG claim validation','TensorFlow freight estimation; separate ESG classification and NLP claim analysis','app/services/analytics/','Scope 3 estimates and ESG evidence comparisons'],
 ['DevSecOps: CI/CD for carbon accounting platforms','GitHub Actions → quality gate → recorded verification evidence','.github/workflows/quality.yml','Security and test records'],
 ['Data Governance: automated audit trail systems','Evidence snapshots → hashes and signatures → auditor review','app/services/audit/','Integrity and audit records'],
 ['Reporting: automated TCFD/GHG Protocol report generation','Period evidence → emissions inventory and four TCFD pillars → draft report','app/services/reporting/disclosure.py','Draft disclosure; missing evidence remains explicit'],
 ['Standards: GHG Protocol, TCFD, SEC climate rules, EU CSRD','Source register → technical controls → human review','app/services/compliance/','Regulatory readiness, not legal certification'],
] as const
export default function TechnologyArchitecture({openRequirements}:{openRequirements:()=>void}){
 const [selected,setSelected]=useState(0)
 const item=technologies[selected]
 return <section className="exam-technology"><h2>Technology &amp; Standards Architecture</h2><p>Implementation map. This is not a live execution trace; use Deployment &amp; security for service probes.</p><div className="exam-tech-grid">{technologies.map((t,i)=><button type="button" key={t[0]} aria-pressed={selected===i} onClick={()=>setSelected(i)}>{t[0]}</button>)}</div><article className="exam-tech-detail"><h3>{item[0]}</h3><p>{item[1]}</p><p>Source: <code>{item[2]}</code></p><p>Output: {item[3]}</p><button type="button" onClick={openRequirements}>Open examination requirements →</button></article></section>
}
