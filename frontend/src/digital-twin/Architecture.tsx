import { useState } from 'react'
type Props = { engine:string; recorded:boolean; running:boolean; failed:boolean; phase:string }
const engines = [
 ['ledger','Carbon credits','Hyperledger Fabric','Inspect lifecycle and allocation'],
 ['emissions','Emissions','Calculation / TensorFlow','Scope 1, 2 and 3'],
 ['assurance','Evidence assurance','SHA-256 / Ed25519','Check signed evidence'],
 ['greenwashing','Greenwashing','spaCy / Random Forest','Compare claims and records'],
 ['quality','DevSecOps','Quality gate / SBOM','Inspect historical test evidence'],
 ['compliance','Compliance','Regulatory register','Assess disclosure readiness'],
]
export default function Architecture({engine,recorded,running,failed,phase}:Props){
 const [inspect,setInspect]=useState('Select a component to inspect its role.')
 const active=engines.findIndex(e=>e[0]===engine)
 const preparing=phase==='Preparing verification'
 const executing=phase==='Executing verification'
 const awaiting=phase==='Awaiting approval'
 const planned=awaiting||executing||recorded
 const route=`M 420 286 H 455 V ${58+active*65} H 490`
 function node(x:number,y:number,w:number,h:number,title:string,sub:string,description:string,selected=false){return <g key={title} className="tech-node" role="button" tabIndex={0} aria-label={title} onClick={()=>setInspect(description)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();setInspect(description)}}}>
 <rect x={x} y={y} width={w} height={h} rx="5" className={selected?'node selected-node':'node'}/><circle cx={x+15} cy={y+17} r="3" fill={selected?'#a7b8ad':'#666666'}/><text x={x+27} y={y+21} className="node-title">{title}</text><text x={x+15} y={y+39} className="node-sub">{sub}</text></g>}
 return <section className={`architecture ${failed?"workflow-error":recorded?"workflow-recorded":awaiting?"workflow-awaiting":running?"workflow-running":"workflow-idle"}`}><div className="architecture-label"><span>SYSTEM WORKSPACE</span><span>{failed?'Request failed':awaiting?'Awaiting authorization':running?phase:recorded?'Execution recorded':'Selected workflow · ready'}</span></div><div className="canvas-scroll"><svg viewBox="0 0 1080 450" className="topology" aria-label="carbon-assurance system architecture">
 <defs><marker id="arrow" markerWidth="7" markerHeight="7" refX="6" refY="3" orient="auto"><path d="M0 0 L6 3 L0 6" fill="#8da79a"/></marker><pattern id="dots" width="20" height="20" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r=".65" fill="#dce4df"/></pattern></defs><rect width="1080" height="450" fill="url(#dots)"/>
 {[[20,'01 / SOURCES'],[245,'02 / CONTROL'],[490,'03 / VERIFICATION'],[820,'04 / OUTPUT']].map(([x,t])=><text key={t} x={x} y="20" className="zone-label">{t}</text>)}
 <g className="wires"><path d="M195 58 H220 V123 H195"/><path d="M108 148 V163"/><path d="M108 213 V228"/><path d="M195 318 H220 V156 H245"/><path d="M332 181 V196"/><path d="M332 246 V261"/><path d="M332 311 V326"/>{engines.map((e,i)=><path key={e[0]} d={`M420 286 H455 V${58+i*65} H490`}/>)}{engines.map((e,i)=><path key={e[0]} d={`M760 ${58+i*65} H790 V221 H820`}/>)}<path d="M910 246 V280"/></g>
 {planned&&!failed&&
 <g className="selected-wire">
 <path d="M195 318 H220 V156 H245 M332 181 V196 M332 246 V261"/>
 {recorded&&<><path d={route}/><path d={`M760 ${58+active*65} H790 V221 H820`}/><path d="M332 311 V326"/></>}
 </g>}
 {!failed&&(preparing||executing)&&
 <g className="route-packet">
 {preparing&&<path d="M195 318 H220 V156 H245"/>}
 {executing&&<path d={route}/>}
 </g>}
 {node(20,33,175,50,'IoT meters','Simulated telemetry','Electricity and gas meter sources; background ingestion, not triggered by CSV verification.')}
 {node(20,98,175,50,'MQTT broker','Mosquitto','Receives meter messages for ingestion.')}
 {node(20,163,175,50,'InfluxDB','Time-series storage','Stores telemetry from the ingestion worker.')}
 {node(20,228,175,50,'PostgreSQL','Evidence and records','Stores reporting records, evidence and audit data.')}
 {node(20,293,175,50,'CSV evidence','Upload / demo dataset','The selected CSV is submitted to the verification API.',preparing||planned)}
 {node(245,131,175,50,'FastAPI','Authenticated request','Accepts evidence and enforces session access.',preparing||planned)}
 {node(245,196,175,50,'Qwen 3.5','Local AI routing','Classifies the instruction; does not authorize execution.',planned)}
 {node(245,261,175,50,'Authorization','Explicit approval','Binds approval to the evidence and workflow.',planned)}
 {node(245,326,175,50,'Audit records','PostgreSQL','Persists execution results and events.',recorded)}
 {engines.map((e,i)=>node(490,33+i*65,270,50,e[1],e[2],e[3],engine===e[0]&&(executing||recorded)))}
 {node(820,196,240,50,'Verification findings','Recorded backend result','Results may be flagged, incomplete or require human review.',recorded)}
 {node(820,280,240,50,'Review & disclosure','Human decision','Readiness findings do not establish legal compliance or independent assurance.')}
 <text x="20" y="420" className="node-sub">Grey: architecture context</text><text x="245" y="420" className="node-sub">Highlight: request state</text><text x="490" y="420" className="node-sub">Motion: pending request, not internal telemetry</text>
 </svg></div><div className="inspector">{inspect}</div></section>
}
