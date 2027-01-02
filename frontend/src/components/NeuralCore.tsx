import { useEffect, useRef } from 'react'
export default function NeuralCore({ active = false }: { active?: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const c = ref.current
    if (!c) return
    const ctx = c.getContext('2d')
    if (!ctx) return
    const pts = Array.from({ length: 1150 }, (_, i) => {
      const y = 1 - (2 * (i + 0.5)) / 1150,
        a = i * 2.39996323,
        r = Math.sqrt(1 - y * y)
      return [r * Math.cos(a), y, r * Math.sin(a)]
    })
    let frame = 0,
      visible = true
    const reduce = matchMedia('(prefers-reduced-motion: reduce)')
    const observer = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting
    })
    observer.observe(c)
    const draw = (ms: number) => {
      if (visible) {
        const w = c.clientWidth,
          h = c.clientHeight,
          d = Math.min(devicePixelRatio || 1, 2)
        if (c.width !== Math.round(w * d) || c.height !== Math.round(h * d)) {
          c.width = Math.round(w * d)
          c.height = Math.round(h * d)
        }
        ctx.setTransform(d, 0, 0, d, 0, 0)
        ctx.clearRect(0, 0, w, h)
        const x = w / 2,
          y = h / 2,
          R = Math.min(w * 0.27, h * 0.32),
          t = reduce.matches ? 0 : ms * 0.00032 * (active ? 2.2 : 1)
        const orbit = (front: boolean) => {
          for (let i = 0; i < 5; i++) {
            const a = (i * Math.PI) / 5 + t * 0.16,
              rx = R * (1.28 + i * 0.085),
              ry = R * (0.43 + i * 0.06)
            ctx.save()
            ctx.translate(x, y)
            ctx.rotate(a)
            ctx.beginPath()
            ctx.ellipse(
              0,
              0,
              rx,
              ry,
              0,
              front ? 0 : Math.PI,
              front ? Math.PI : 2 * Math.PI,
            )
            ctx.strokeStyle = active
              ? 'rgba(45,130,78,.32)'
              : 'rgba(48,112,77,.18)'
            ctx.lineWidth = 0.75
            ctx.stroke()
            for (let j = 0; j < 4; j++) {
              const p =
                (t * (1.3 + i * 0.16) + (j * Math.PI) / 2 + i) % (2 * Math.PI)
              if (p < Math.PI !== front) continue
              ctx.beginPath()
              ctx.arc(
                Math.cos(p) * rx,
                Math.sin(p) * ry,
                j === 0 ? 2.8 : 1.4,
                0,
                7,
              )
              ctx.fillStyle = j === 0 ? '#287b51' : '#83b69a'
              ctx.fill()
            }
            ctx.restore()
          }
        }
        orbit(false)
        const g = ctx.createRadialGradient(
          x - R * 0.3,
          y - R * 0.35,
          0,
          x,
          y,
          R,
        )
        g.addColorStop(0, 'rgba(236,248,239,.72)')
        g.addColorStop(0.7, 'rgba(162,208,177,.2)')
        g.addColorStop(1, 'rgba(58,127,83,.1)')
        ctx.beginPath()
        ctx.arc(x, y, R, 0, 7)
        ctx.fillStyle = g
        ctx.fill()
        ctx.strokeStyle = '#b2ceba'
        ctx.stroke()
        const projected = pts
          .map(([a, b, z]) => [
            a * Math.cos(t) + z * Math.sin(t),
            b,
            z * Math.cos(t) - a * Math.sin(t),
          ])
          .sort((a, b) => a[2] - b[2])
        for (const [a, b, z] of projected) {
          const s = 1 + z * 0.12
          ctx.beginPath()
          ctx.arc(
            x + a * R * s * 0.9,
            y + b * R * s * 0.9,
            0.6 + (z + 1) * 0.48,
            0,
            7,
          )
          ctx.fillStyle = 'rgba(29,112,63,' + (0.1 + (z + 1) * 0.34) + ')'
          ctx.fill()
        }
        orbit(true)
      }
      frame = requestAnimationFrame(draw)
    }
    frame = requestAnimationFrame(draw)
    return () => {
      cancelAnimationFrame(frame)
      observer.disconnect()
    }
  }, [active])
  return (
    <canvas
      ref={ref}
      className="neural-canvas"
      aria-label={
        active
          ? 'Animated neural sphere, analysis request in progress'
          : 'Animated neural sphere, decorative motion'
      }
      role="img"
    />
  )
}
