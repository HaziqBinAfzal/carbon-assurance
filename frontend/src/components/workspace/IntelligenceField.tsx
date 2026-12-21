import { Canvas, useFrame } from '@react-three/fiber'
import { useMemo, useRef } from 'react'
import * as THREE from 'three'

function Structure() {
  const group = useRef<THREE.Group>(null)

  const geometry = useMemo(() => {
    const positions: number[] = []

    for (let layer = 0; layer < 48; layer++) {
      const y = (layer - 23.5) * 0.045

      for (let i = 0; i < 240; i++) {
        for (const j of [i, i + 1]) {
          const t = j / 240 * Math.PI * 2
          const r = 1.65
            + 0.24 * Math.cos(6 * t + layer * 0.075)
            + 0.12 * Math.sin(layer * 0.19)

          positions.push(
            r * Math.cos(t),
            y + 0.16 * Math.sin(t * 3 + layer * 0.08),
            r * Math.sin(t)
          )
        }
      }
    }

    const g = new THREE.BufferGeometry()
    g.setAttribute(
      'position',
      new THREE.Float32BufferAttribute(positions, 3)
    )
    return g
  }, [])

  useFrame(({ clock }, delta) => {
    if (!group.current) return
    if (window.matchMedia(
      '(prefers-reduced-motion: reduce)'
    ).matches) return

    group.current.rotation.y += Math.min(delta, 0.05) * 0.12
    group.current.rotation.z =
      Math.sin(clock.elapsedTime * 0.3) * 0.06
  })

  return (
    <group ref={group} rotation={[0.18, 0, -0.12]}>
      <lineSegments geometry={geometry}>
        <lineBasicMaterial
          color="#a0aaa4"
          transparent
          opacity={0.32}
          blending={THREE.NormalBlending}
          depthWrite={false}
        />
      </lineSegments>

      <mesh rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[2.08, 0.008, 6, 180]} />
        <meshBasicMaterial
          color="#b8b8b8"
          transparent
          opacity={0.35}
        />
      </mesh>
    </group>
  )
}

export default function IntelligenceField() {
  return (
    <div
      aria-hidden="true"
      style={{
        width: '100%',
        height: 'clamp(220px, 36vh, 390px)',
        overflow: 'hidden',
        pointerEvents: 'none'
      }}
    >
      <Canvas
        dpr={[1, 1.5]}
        camera={{
          position: [4, 3.5, 6],
          fov: 36
        }}
        gl={{ alpha: true, antialias: true }}
        fallback={<div>carbon-assurance</div>}
      >
        <Structure />
      </Canvas>
    </div>
  )
}
