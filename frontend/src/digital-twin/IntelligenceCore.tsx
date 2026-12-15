import type { ReactNode } from 'react'
import { Canvas, useFrame } from '@react-three/fiber'
import { BufferGeometry, Float32BufferAttribute, ShaderMaterial, Color } from 'three'
import { useMemo, useEffect, useState } from 'react'
const engines = [['ledger','Carbon credits','Ledger integrity'],['emissions','Emissions','Scope 1, 2 & 3'],['assurance','Evidence assurance','Cryptographic integrity'],['greenwashing','Claim analysis','Consistency & benchmarks'],['quality','DevSecOps','Software quality'],['compliance','Regulatory readiness','Disclosure review']] as const
function Field({phase,reduced}:{phase:string;reduced:boolean}) {
 const geometry=useMemo(()=>{const g=new BufferGeometry();const p:number[]=[],s:number[]=[],t:number[]=[];for(let i=0;i<64;i++)for(let j=0;j<112;j++)for(const k of [j,j+1]){p.push(0,0,0);s.push((i+.5)/64);t.push(k/112)}g.setAttribute('position',new Float32BufferAttribute(p,3));g.setAttribute('seed',new Float32BufferAttribute(s,1));g.setAttribute('along',new Float32BufferAttribute(t,1));return g},[])
 const material=useMemo(()=>new ShaderMaterial({transparent:true,depthWrite:false,uniforms:{time:{value:0},tone:{value:new Color('#287456')}},vertexShader:`attribute float seed;attribute float along;uniform float time;varying float opacity;void main(){float z=2.0*along-1.0;float r=sqrt(max(0.0,1.0-z*z));float a=seed*6.2831853+2.4*z+0.65*sin(4.0*z+seed*12.56637+time*.45);vec3 p=vec3(r*cos(a),z,r*sin(a)); p*=1.0+0.055*sin(5.0*a+4.0*z+time*.5);float b=.38; p.xy=mat2(cos(b),-sin(b),sin(b),cos(b))*p.xy;float c=.45+time*.07;p.xz=mat2(cos(c),-sin(c),sin(c),cos(c))*p.xz;opacity=.07+.36*smoothstep(-.9,.9,p.z);gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.0);}`,fragmentShader:`uniform vec3 tone;varying float opacity;void main(){gl_FragColor=vec4(tone,opacity);}`}),[])
 useEffect(()=>()=>{geometry.dispose();material.dispose()},[geometry,material])
 useEffect(()=>{material.uniforms.tone.value.set(phase==='Awaiting approval'?'#9b793f':phase==='Review error'?'#a34b42':'#287456')},[phase,material])
 useFrame((_,dt)=>{if(!reduced)material.uniforms.time.value+=Math.min(dt,.05)*(phase==='Executing verification'?2:phase==='Awaiting approval'?.2:1)})
 return <lineSegments geometry={geometry} material={material} frustumCulled={false}/>
}
export default function Core({engine,phase,onSelect,locked,mode,children}:{engine:string;phase:string;onSelect?:(id:string)=>void;locked?:boolean;mode:'chat'|'verify';children:ReactNode}){
 const [reduced,setReduced]=useState(()=>window.matchMedia('(prefers-reduced-motion: reduce)').matches)
 useEffect(()=>{const m=window.matchMedia('(prefers-reduced-motion: reduce)');const f=()=>setReduced(m.matches);m.addEventListener('change',f);return()=>m.removeEventListener('change',f)},[])
 return <section className="system" data-phase={phase} aria-label="Verification workspace">
 <div className="inputs"><h2>Evidence</h2>{[['Industrial data','MQTT / InfluxDB'],['Evidence files','CSV input'],['Data records','PostgreSQL']].map(([n,t])=><div className="source" key={n}><b>{n}</b><span>{t}</span></div>)}</div>
 <div className="intelligence"><div className="core-visual"><h2>Intelligence</h2><div className="field"><Canvas camera={{position:[0,0,3.65],fov:38}} dpr={1} frameloop={reduced?'demand':'always'} fallback={<div>Visualization unavailable</div>}><Field phase={phase} reduced={reduced}/></Canvas></div><div className="state" aria-live="polite">{phase}</div><span className="gate">{mode==='chat'?'Local reasoning · Advisory only':'Plan / Authorize / Execute'}</span></div>{children}</div>
 <div className="outputs"><h2>Verification</h2>{engines.map(([id,n,t])=><button type="button" key={id} disabled={locked} aria-pressed={id===engine} className={id===engine?'chosen':''} onClick={()=>onSelect?.(id)}><div><b>{n}</b><span>{t}</span>{id===engine&&!['Ready to verify','Ready to assist','Thinking','Loading conversation'].includes(phase)&&<span className="operation">{phase}</span>}</div><i/></button>)}</div>
 </section>
}
