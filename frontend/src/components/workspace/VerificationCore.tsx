import { useEffect, useRef, useState } from 'react'
import './VerificationCore.css'

type Props = {
  phase: string
}

type Point = [number, number, number]

const TAU = Math.PI * 2

const particles: Point[] = Array.from(
  {length:1600},(_,i)=>{
    const y=1-2*i/1599
    const r=Math.sqrt(Math.max(0,1-y*y))
    const a=i*Math.PI*(3-Math.sqrt(5))

    return [
      Math.cos(a)*r,
      y,
      Math.sin(a)*r
    ]
  }
)

function rotate(
  point:Point,
  yaw:number,
  pitch:number
):Point {
  const [x,y,z]=point

  const xx=x*Math.cos(yaw)-z*Math.sin(yaw)
  const zz=x*Math.sin(yaw)+z*Math.cos(yaw)

  return [
    xx,
    y*Math.cos(pitch)-zz*Math.sin(pitch),
    y*Math.sin(pitch)+zz*Math.cos(pitch)
  ]
}

export default function VerificationCore({
  phase
}:Props) {
  const canvas=useRef<HTMLCanvasElement>(null)
  const clock=useRef(0)

  const [paused,setPaused]=useState(
    ()=>window.matchMedia(
      '(prefers-reduced-motion: reduce)'
    ).matches
  )

  const active=
    /executing|preparing|analyzing|loading/i.test(phase)

  const failed=/error|failed/i.test(phase)

  useEffect(()=>{
    const el=canvas.current
    if(!el)return

    const ctx=el.getContext('2d')
    if(!ctx)return

    let frame=0
    let previous=0
    let lastPaint=0

    const motionQuery=window.matchMedia(
      '(prefers-reduced-motion: reduce)'
    )

    const reduceMotion=(e:MediaQueryListEvent)=>{
      if(e.matches)setPaused(true)
    }

    motionQuery.addEventListener(
      'change',reduceMotion
    )

    function draw(now:number) {
      if(!el||!ctx)return

      const w=el.clientWidth
      const h=el.clientHeight

      if(!w||!h)return

      const dpr=Math.min(
        window.devicePixelRatio||1,1.5
      )

      const pw=Math.round(w*dpr)
      const ph=Math.round(h*dpr)

      if(el.width!==pw||el.height!==ph){
        el.width=pw
        el.height=ph
      }

      ctx.setTransform(dpr,0,0,dpr,0,0)
      ctx.clearRect(0,0,w,h)

      const delta=previous
        ?Math.min((now-previous)/1000,.05)
        :0

      previous=now

      if(!paused&&!document.hidden){
        clock.current+=delta*(active?1.7:1)
      }

      const t=clock.current

      const cx=w/2
      const cy=h*.49

      const radius=Math.min(
        h*.335,w*.30,180
      )

      const yaw=t*.28
      const pitch=-.23+Math.sin(t*.19)*.08

      const project=(p:Point)=>{
        const perspective=3.8/(3.8-p[2])

        return {
          x:cx+p[0]*radius*perspective,
          y:cy+p[1]*radius*perspective,
          z:p[2],
          scale:perspective
        }
      }

      // Atmospheric light field

      const atmosphere=ctx.createRadialGradient(
        cx,cy,radius*.2,
        cx,cy,radius*1.95
      )

      atmosphere.addColorStop(
        0,'rgba(47,136,85,.16)'
      )

      atmosphere.addColorStop(
        .48,'rgba(75,154,105,.08)'
      )

      atmosphere.addColorStop(
        1,'rgba(75,154,105,0)'
      )

      ctx.fillStyle=atmosphere
      ctx.fillRect(0,0,w,h)

      // Precision calibration rings

      for(const multiplier of [1.27,1.43]){
        ctx.beginPath()
        ctx.strokeStyle='rgba(53,109,74,.15)'
        ctx.lineWidth=.7

        ctx.arc(
          cx,cy,radius*multiplier,0,TAU
        )

        ctx.stroke()
      }

      for(let i=0;i<72;i++){
        const a=i*TAU/72
        const outer=radius*1.43
        const inner=outer-(i%6===0?8:3)

        ctx.beginPath()

        ctx.strokeStyle=i%6===0
          ?'rgba(42,103,67,.45)'
          :'rgba(42,103,67,.18)'

        ctx.moveTo(
          cx+Math.cos(a)*inner,
          cy+Math.sin(a)*inner
        )

        ctx.lineTo(
          cx+Math.cos(a)*outer,
          cy+Math.sin(a)*outer
        )

        ctx.stroke()
      }

      // Three-dimensional orbital geometry

      const orbitPoint=(
        a:number,
        index:number
      ):Point=>{
        const distance=1.34+index*.10

        const x=Math.cos(a)*distance
        const y=Math.sin(a)*distance

        return rotate(
          [x,y,0],
          .35+index*.92+t*.045,
          .92+index*.45
        )
      }

      function drawOrbits(front:boolean){
        if(!ctx)return

        for(let ring=0;ring<3;ring++){

          for(let i=0;i<100;i++){
            const a=i*TAU/100

            const p=project(
              orbitPoint(a,ring)
            )

            const q=project(
              orbitPoint(a+TAU/100,ring)
            )

            if(((p.z+q.z)/2>=0)!==front){
              continue
            }

            ctx.beginPath()

            ctx.strokeStyle=front
              ?'rgba(40,119,73,.52)'
              :'rgba(65,121,82,.15)'

            ctx.lineWidth=front?1.05:.7

            ctx.moveTo(p.x,p.y)
            ctx.lineTo(q.x,q.y)
            ctx.stroke()
          }

          // Moving orbital energy particles

          for(let j=0;j<3;j++){
            const a=t*(.65+ring*.15)
              +j*TAU/3+ring*1.2

            const p=project(
              orbitPoint(a,ring)
            )

            if((p.z>=0)!==front)continue

            const halo=ctx.createRadialGradient(
              p.x,p.y,0,p.x,p.y,10
            )

            halo.addColorStop(
              0,'rgba(39,153,89,.40)'
            )

            halo.addColorStop(
              1,'rgba(39,153,89,0)'
            )

            ctx.fillStyle=halo
            ctx.fillRect(
              p.x-10,p.y-10,20,20
            )

            ctx.beginPath()
            ctx.fillStyle=front
              ?'#247c49'
              :'#91b49c'

            ctx.arc(
              p.x,p.y,
              front?3.1:1.8,
              0,TAU
            )

            ctx.fill()
          }
        }
      }

      drawOrbits(false)

      // Volumetric spherical body

      const body=ctx.createRadialGradient(
        cx-radius*.35,
        cy-radius*.42,
        radius*.05,
        cx,cy,radius*1.05
      )

      body.addColorStop(
        0,'rgba(255,255,255,.82)'
      )

      body.addColorStop(
        .5,'rgba(168,208,180,.19)'
      )

      body.addColorStop(
        1,'rgba(35,112,66,.11)'
      )

      ctx.beginPath()
      ctx.arc(cx,cy,radius,0,TAU)
      ctx.fillStyle=body
      ctx.fill()

      // Project and depth-sort surface particles

      const projected=particles.map(
        (point,i)=>{
          const p=rotate(point,yaw,pitch)

          const wave=
            Math.sin(i*.071-t*1.5)*.009

          return project([
            p[0]*(1+wave),
            p[1]*(1+wave),
            p[2]*(1+wave)
          ])
        }
      ).sort((a,b)=>a.z-b.z)

      for(const p of projected){
        const depth=Math.max(
          0,Math.min(1,(p.z+1)/2)
        )

        const opacity=.08+depth*.78

        ctx.beginPath()

        ctx.fillStyle=
          `rgba(20,92,51,${opacity})`

        ctx.arc(
          p.x,p.y,
          (.55+depth*.82)*p.scale,
          0,TAU
        )

        ctx.fill()
      }

      // Flowing surface pathways

      for(let path=0;path<5;path++){

        for(let i=0;i<110;i++){
          const pointAt=(a:number):Point=>{
            const latitude=
              .25*Math.sin(a*2+path*1.7)
              +(path-2)*.23

            const c=Math.cos(latitude)

            return rotate([
              Math.cos(a)*c,
              Math.sin(latitude),
              Math.sin(a)*c
            ],yaw,pitch)
          }

          const a=i*TAU/110

          const p=project(pointAt(a))
          const q=project(
            pointAt(a+TAU/110)
          )

          if(p.z<.03||q.z<.03)continue

          const energy=
            (Math.sin(a*3-t*2+path)+1)/2

          ctx.beginPath()

          ctx.strokeStyle=
            `rgba(36,137,76,${.12+energy*.5})`

          ctx.lineWidth=.7+energy*.9

          ctx.moveTo(p.x,p.y)
          ctx.lineTo(q.x,q.y)
          ctx.stroke()
        }
      }

      // Fine silhouette

      ctx.beginPath()

      ctx.strokeStyle=
        'rgba(36,108,63,.25)'

      ctx.lineWidth=.85

      ctx.arc(
        cx,cy,radius*1.035,0,TAU
      )

      ctx.stroke()

      drawOrbits(true)

      // Technical annotations

      if(w>=680){
        const nodes=[
          {
            side:-1,
            level:-1,
            id:'01',
            title:'EVIDENCE INGESTION',
            sub:'Collection & validation'
          },
          {
            side:1,
            level:-1,
            id:'02',
            title:'STANDARDS INTELLIGENCE',
            sub:'Requirement assessment'
          },
          {
            side:-1,
            level:1,
            id:'03',
            title:'BLOCKCHAIN TRUST',
            sub:'Ledger & evidence integrity'
          },
          {
            side:1,
            level:1,
            id:'04',
            title:'LOCAL AI ANALYSIS',
            sub:'Grounded interpretation'
          }
        ]

        for(const node of nodes){
          const side=node.side

          const end=cx+side*Math.min(
            w*.46,440
          )

          const yy=cy+
            node.level*radius*.88

          ctx.beginPath()

          ctx.strokeStyle='#9ab5a1'
          ctx.lineWidth=.8

          ctx.moveTo(
            cx+side*radius*.91,
            cy+node.level*radius*.48
          )

          ctx.lineTo(
            cx+side*radius*1.34,yy
          )

          ctx.lineTo(end,yy)
          ctx.stroke()

          ctx.beginPath()
          ctx.fillStyle='#397c58'
          ctx.arc(end,yy,2.5,0,TAU)
          ctx.fill()

          ctx.textAlign=
            side<0?'left':'right'

          ctx.font='600 10px system-ui'
          ctx.fillStyle='#244f36'

          ctx.fillText(
            `${node.id} / ${node.title}`,
            end,yy-12
          )

          ctx.font='10px system-ui'
          ctx.fillStyle='#688171'

          ctx.fillText(
            node.sub,end,yy+16
          )
        }
      }
    }

    function tick(now:number){
      if(document.hidden){
        previous=0
      }else if(now-lastPaint>=1000/40){
        draw(now)
        lastPaint=now
      }

      if(!paused){
        frame=requestAnimationFrame(tick)
      }
    }

    const observer=new ResizeObserver(()=>{
      if(paused)draw(performance.now())
    })

    observer.observe(el)

    draw(performance.now())

    if(!paused){
      frame=requestAnimationFrame(tick)
    }

    return ()=>{
      cancelAnimationFrame(frame)
      observer.disconnect()

      motionQuery.removeEventListener(
        'change',reduceMotion
      )
    }
  },[paused,active])

  return (
    <section className="vc-core vc-core-precision">

      <div className="vc-top">
        <span>
          carbon-assurance / INTELLIGENCE CORE
        </span>

        <button
          type="button"
          aria-pressed={paused}
          onClick={()=>setPaused(v=>!v)}
        >
          <span aria-hidden="true">
            {paused?'▷':'Ⅱ'}
          </span>

          {paused?'Resume motion':'Pause motion'}
        </button>
      </div>

      <canvas
        ref={canvas}
        aria-hidden="true"
        className="vc-canvas"
      />

      <div
        className="vc-status"
        data-error={failed}
        aria-live="polite"
      >
        <i className={
          active&&!paused?'active':''
        }/>

        {phase}
      </div>

      <div className="vc-caption">
        Evidence · Intelligence · Accountability
      </div>

      <div className="vc-visual-boundary">
        Conceptual intelligence visualization
      </div>

    </section>
  )
}
