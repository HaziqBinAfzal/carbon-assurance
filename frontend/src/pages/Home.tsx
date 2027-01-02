import { useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { useProfile } from '../lib/session'
import './premium-home.css'

const nodes = [
  { x:143,y:65,name:'IoT telemetry',path:'/emissions',d:'M131 76V54M131 76H156M135 69L141 61L147 65L155 54' },
  { x:143,y:175,name:'Evidence',path:'/evidence',d:'M135 163H146L152 169V187H135ZM146 163V169H152M139 175H148M139 180H148' },
  { x:143,y:285,name:'TensorFlow',path:'/emissions',d:'M132 296V284H138V296ZM141 296V274H147V296ZM150 296V279H156V296Z' },
  { x:557,y:65,name:'Fabric ledger',path:'/credits',d:'M545 59L557 52L569 59V72L557 79L545 72ZM545 59L557 66L569 59M557 66V79' },
  { x:557,y:175,name:'Compliance',path:'/regulatory',d:'M557 162L568 167V177Q568 184 557 189Q546 184 546 177V167ZM551 175L556 180L564 171' },
  { x:557,y:285,name:'Reporting',path:'/reports',d:'M546 273H568V297H546ZM550 291V285M557 291V279M564 291V282' },
]
function Sphere(){
 const ref=useRef<HTMLCanvasElement>(null)
 useEffect(()=>{
  const ctx=ref.current?.getContext('2d'); if(!ctx)return
  const pts=Array.from({length:1100},(_,i)=>{const y=1-2*(i+.5)/1100,a=i*2.399963,r=Math.sqrt(1-y*y);return [Math.cos(a)*r,y,Math.sin(a)*r]})
  const reduce=matchMedia('(prefers-reduced-motion: reduce)');let frame=0
  function draw(t:number){if(!ctx)return;const a=reduce.matches?0:t*.00023;ctx.clearRect(0,0,528,528);ctx.save();ctx.translate(264,264)
   const g=ctx.createRadialGradient(-50,-60,10,0,0,180);g.addColorStop(0,'rgba(222,242,226,.9)');g.addColorStop(1,'rgba(176,217,188,.15)');ctx.fillStyle=g;ctx.beginPath();ctx.arc(0,0,178,0,Math.PI*2);ctx.fill();ctx.strokeStyle='rgba(86,146,105,.22)';ctx.stroke()
   pts.map(([x,y,z])=>[x*Math.cos(a)+z*Math.sin(a),y,z*Math.cos(a)-x*Math.sin(a)]).sort((p,q)=>p[2]-q[2]).forEach(([x,y,z])=>{ctx.fillStyle=`rgba(54,128,78,${.12+(z+1)*.25})`;ctx.beginPath();ctx.arc(x*174,y*174,1.05+(z+1)*.65,0,Math.PI*2);ctx.fill()})
   for(let j=0;j<5;j++){ctx.save();ctx.rotate(j*Math.PI/5+a*.4);const ry=50+25*Math.sin(a+j);ctx.strokeStyle='rgba(75,143,96,.35)';ctx.lineWidth=1.3;ctx.beginPath();ctx.ellipse(0,0,237,ry,0,0,Math.PI*2);ctx.stroke();const b=a*(2+j*.4)+j*2;ctx.fillStyle='#4d9965';ctx.beginPath();ctx.arc(237*Math.cos(b),ry*Math.sin(b),4,0,Math.PI*2);ctx.fill();ctx.restore()}
   ctx.restore();frame=requestAnimationFrame(draw)
  }
  frame=requestAnimationFrame(draw);return()=>cancelAnimationFrame(frame)
 },[])
 return <canvas className="neural-canvas" ref={ref} width={528} height={528} aria-label="Illustrative rotating neural sphere" role="img"/>
}
export default function Home(){
 const role=useProfile()?.role;const admin=role==='administrator';
 const allowed=(path:string)=>admin||(path==='/evidence'&&role==='auditor')||(path==='/credits'&&role==='operator')
 return <main className="premium-home">
  <div className="premium-mast"><b>CARBON ASSURANCE</b><span>● SYSTEM CONCEPT</span></div>
  <div className="premium-heading"><h1>Environmental intelligence, in motion.</h1><p>Connected evidence. Continuous verification.</p></div>
  <svg viewBox="0 0 700 350" className="premium-stage">
   <defs><pattern id="premium-grid" width="15" height="15" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r=".6" fill="#d8e5db"/></pattern></defs>
   <rect width="700" height="350" fill="url(#premium-grid)"/>
   <g stroke="#a9c7b1" strokeDasharray="3 6" fill="none"><path d="M143 65L350 175L557 65M143 175H557M143 285L350 175L557 285"/></g>
   <g fill="#62a77a" className="premium-motion">{nodes.map((n,i)=><circle key={n.name} r="2.5"><animateMotion dur={`${[4,3,4.5,4,3.5,4.2][i]}s`} repeatCount="indefinite" path={i<3?`M167 ${n.y}L350 175`:`M350 175L533 ${n.y}`}/></circle>)}</g>
   {nodes.map(n=>{const graphic=<><circle cx={n.x} cy={n.y} r="23" fill="#f9fcf9" stroke="#9dbfa7"/><path d={n.d} stroke="#477c58" strokeWidth="1.4" fill="none" strokeLinejoin="round"/><text x={n.x} y={n.y+38} textAnchor="middle" fontSize="11" fill="#41684e">{n.name}</text></>;return allowed(n.path)?<Link key={n.name} to={n.path} aria-label={n.name} className="premium-node">{graphic}</Link>:<g key={n.name}>{graphic}</g>})}
   <foreignObject x="218" y="43" width="264" height="264"><Sphere/></foreignObject>
   <text x="350" y="317" fontSize="9" letterSpacing="2.2" textAnchor="middle" fill="#477c58">QWEN INTELLIGENCE</text>
  </svg>
  <div className="premium-actions">{admin?<><Link className="premium-primary" to="/esg">Open intelligence ↗</Link><Link className="premium-secondary" to="/evidence?upload=1">＋ Upload evidence</Link></>:<Link className="premium-primary" to={role==='auditor'?'/evidence':'/credits'}>Open workspace ↗</Link>}</div>
  <footer>Evidence pipeline · Intelligence engines · Verification network</footer>
 </main>
}
