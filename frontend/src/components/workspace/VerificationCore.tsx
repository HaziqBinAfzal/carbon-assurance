import { useEffect, useRef, useState } from 'react'
import './VerificationCore.css'

type Props = {
  phase: string
}

export default function VerificationCore({phase}:Props){
  const canvas = useRef<HTMLCanvasElement>(null)
  const [paused,setPaused] = useState(
    ()=>window.matchMedia('(prefers-reduced-motion: reduce)').matches
  )

  const active = /executing|preparing|analyzing/i.test(phase)

  useEffect(()=>{
    const el = canvas.current
    if(!el) return
    const ctx = el.getContext('2d')
    if(!ctx) return

    let frame = 0
    let angle = 0
    let previous = 0

    const points = Array.from({length:1100},(_,i)=>{
      const y = 1-2*i/1099
      const r = Math.sqrt(1-y*y)
      const a = i*Math.PI*(3-Math.sqrt(5))
      return [Math.cos(a)*r,y,Math.sin(a)*r]
    })

    function draw(now:number){
      if(!el || !ctx) return

      const w = el.clientWidth
      const h = el.clientHeight
      if(!w || !h) return

      const dpr = Math.min(window.devicePixelRatio||1,1.5)

      if(el.width!==Math.round(w*dpr) ||
         el.height!==Math.round(h*dpr)){
        el.width=Math.round(w*dpr)
        el.height=Math.round(h*dpr)
      }

      ctx.setTransform(dpr,0,0,dpr,0,0)
      ctx.clearRect(0,0,w,h)

      const delta = previous
        ? Math.min((now-previous)/1000,.05)
        : 0

      previous=now

      if(!paused) angle+=delta*(active?.55:.18)

      const cx=w/2
      const cy=h/2
      const r=Math.min(h*.34,w*.26,165)

      const glow=ctx.createRadialGradient(
        cx,cy,r*.1,cx,cy,r*1.8
      )

      glow.addColorStop(0,'rgba(67,151,103,.13)')
      glow.addColorStop(1,'rgba(67,151,103,0)')

      ctx.fillStyle=glow
      ctx.fillRect(0,0,w,h)

      for(let i=0;i<3;i++){
        ctx.beginPath()
        ctx.strokeStyle='rgba(56,118,81,.22)'
        ctx.lineWidth=.7
        ctx.ellipse(
          cx,cy,r+20+i*12,r*.46+i*9,
          i*Math.PI/3+angle*.25,0,Math.PI*2
        )
        ctx.stroke()
      }

      ctx.beginPath()
      ctx.strokeStyle='rgba(56,118,81,.35)'
      ctx.arc(cx,cy,r,0,Math.PI*2)
      ctx.stroke()

      const projected=points.map(([x,y,z])=>{
        const xx=x*Math.cos(angle)-z*Math.sin(angle)
        const zz=x*Math.sin(angle)+z*Math.cos(angle)
        return [xx,y,zz]
      }).sort((a,b)=>a[2]-b[2])

      for(const [x,y,z] of projected){
        const scale=1+z*.09
        ctx.beginPath()
        ctx.fillStyle=
          `rgba(27,104,62,${.14+(z+1)*.37})`

        ctx.arc(
          cx+x*r*scale,
          cy+y*r*scale,
          .65+(z+1)*.55,
          0,Math.PI*2
        )
        ctx.fill()
      }

      if(w>520){
        const nodes=[
          [-1,-.8,'EVIDENCE INGESTION'],
          [1,-.8,'STANDARDS INTELLIGENCE'],
          [-1,.8,'BLOCKCHAIN TRUST'],
          [1,.8,'LOCAL AI ANALYSIS']
        ] as const

        for(const [x,y,label] of nodes){
          const end=cx+x*Math.min(w*.43,370)
          const yy=cy+y*r

          ctx.beginPath()
          ctx.strokeStyle='#a2bca9'
          ctx.lineWidth=.8
          ctx.moveTo(cx+x*r*.82,cy+y*r*.55)
          ctx.lineTo(cx+x*(r+28),yy)
          ctx.lineTo(end,yy)
          ctx.stroke()

          ctx.fillStyle='#398562'
          ctx.beginPath()
          ctx.arc(end,yy,3,0,Math.PI*2)
          ctx.fill()

          ctx.font='10px system-ui'
          ctx.textAlign=x<0?'left':'right'
          ctx.fillStyle='#416950'
          ctx.fillText(label,end,yy-13)
        }
      }

      if(!paused) frame=requestAnimationFrame(draw)
    }

    const observer=new ResizeObserver(()=>{
      if(paused) draw(performance.now())
    })

    observer.observe(el)
    frame=requestAnimationFrame(draw)

    return ()=>{
      cancelAnimationFrame(frame)
      observer.disconnect()
    }
  },[paused,active])

  return (
    <section className="vc-core">
      <div className="vc-top">
        <span>VERIDIAN / VERIFICATION CORE</span>
        <button
          type="button"
          aria-pressed={paused}
          onClick={()=>setPaused(v=>!v)}
        >
          {paused?'Resume motion':'Pause motion'}
        </button>
      </div>

      <canvas
        ref={canvas}
        aria-hidden="true"
        className="vc-canvas"
      />

      <div className="vc-status" aria-live="polite">
        <i className={active?'active':''}/>
        {phase}
      </div>

      <div className="vc-caption">
        Evidence · Intelligence · Accountability
      </div>
    </section>
  )
}
