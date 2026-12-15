import { Canvas, useFrame } from '@react-three/fiber'
import {
  Edges,
  Line,
  RoundedBox,
} from '@react-three/drei'
import { useRef, useState, useEffect } from 'react'
import type { Group } from 'three'
import { engines } from '../core/engines'
import type {
  EngineId,
  EngineStates,
  EngineStatus,
} from '../core/engines'

const colors: Record<EngineStatus, string> = {
  idle: '#969696',
  running: '#eeeeee',
  passed: '#8bbda3',
  failed: '#d18a8a',
  pending: '#c6a775',
}

type Props = {
  states?: EngineStates
  selected?: EngineId | null
  onSelect?: (id: EngineId) => void
}

function Module({
  position,
  status,
  selected,
  onSelect,
  reducedMotion,
}: {
  position: [number, number, number]
  status: EngineStatus
  selected: boolean
  onSelect: () => void
  reducedMotion: boolean
}) {
  const ref = useRef<Group>(null)
  const [hovered, setHovered] = useState(false)

  useFrame((_, delta) => {
    if (!ref.current) return

    const target = selected || hovered ? 1.14 : 1

    const scale = reducedMotion
      ? target
      : ref.current.scale.x +
        (target - ref.current.scale.x) *
        (1 - Math.exp(-delta * 8))

    ref.current.scale.setScalar(scale)
  })

  return (
    <group
      ref={ref}
      position={position}
      onClick={(event) => {
        event.stopPropagation()
        onSelect()
      }}
      onPointerOver={(event) => {
        event.stopPropagation()
        setHovered(true)
      }}
      onPointerOut={() => setHovered(false)}
    >
      {[-0.24, 0, 0.24].map((y, i) => (
        <RoundedBox
          key={i}
          position={[0, y, 0]}
          args={[0.72, 0.12, 0.72]}
          radius={0.015}
          smoothness={2}
        >
          <meshStandardMaterial
            color={selected ? '#cccccc' : '#888888'}
            metalness={0.65}
            roughness={0.32}
          />
          <Edges color={colors[status]} />
        </RoundedBox>
      ))}

      <mesh>
        <boxGeometry args={[0.18, 0.7, 0.18]} />
        <meshStandardMaterial
          color={colors[status]}
          emissive={colors[status]}
          emissiveIntensity={
            status === 'running' ? 0.7 : 0.04
          }
          metalness={0.5}
          roughness={0.3}
        />
      </mesh>
    </group>
  )
}

function Architecture({
  states = {},
  selected,
  onSelect,
  reducedMotion,
}: Props & { reducedMotion: boolean }) {
  const assembly = useRef<Group>(null)

  useFrame((_, delta) => {
    if (!assembly.current || reducedMotion) return

    assembly.current.rotation.y +=
      Math.min(delta, 0.05) * 0.15
  })

  return (
    <group ref={assembly} rotation={[0.08, 0.3, 0]}>
      {Array.from({ length: 7 }, (_, i) => (
        <RoundedBox
          key={i}
          position={[0, (i - 3) * 0.19, 0]}
          args={[1.22, 0.085, 1.22]}
          radius={0.012}
          smoothness={2}
          rotation={[0, i * 0.09, 0]}
        >
          <meshStandardMaterial
            color="#b0b0b0"
            metalness={0.7}
            roughness={0.3}
          />
          <Edges color="#dddddd" />
        </RoundedBox>
      ))}

      <mesh>
        <boxGeometry args={[0.2, 1.35, 0.2]} />
        <meshStandardMaterial
          color="#cccccc"
          metalness={0.65}
          roughness={0.25}
        />
      </mesh>

      {engines.map((engine, index) => {
        const angle = index * Math.PI / 3

        const position: [number, number, number] = [
          Math.cos(angle) * 2.1,
          index % 2 === 0 ? 0.3 : -0.3,
          Math.sin(angle) * 2.1,
        ]

        const status = states[engine.id] ?? 'idle'

        return (
          <group key={engine.id}>
            <Line
              points={[[0, 0, 0], position]}
              color={colors[status]}
              lineWidth={1}
              transparent
              opacity={status === 'idle' ? 0.35 : 0.9}
            />

            <Module
              position={position}
              status={status}
              selected={selected === engine.id}
              reducedMotion={reducedMotion}
              onSelect={() => onSelect?.(engine.id)}
            />
          </group>
        )
      })}
    </group>
  )
}

export default function EvidenceCore(props: Props) {
  const [reducedMotion, setReducedMotion] = useState(
    () => window.matchMedia(
      '(prefers-reduced-motion: reduce)'
    ).matches,
  )

  useEffect(() => {
    const media = window.matchMedia(
      '(prefers-reduced-motion: reduce)'
    )

    const update = () => setReducedMotion(media.matches)

    media.addEventListener('change', update)

    return () => media.removeEventListener('change', update)
  }, [])

  return (
    <div style={{ width: '100%', height: '100%' }}>
      <Canvas
        camera={{
          position: [6, 4.5, 7.5],
          fov: 37,
          near: 0.1,
          far: 100,
        }}
        onCreated={({ camera }) => {
          camera.lookAt(0, 0, 0)
          camera.updateProjectionMatrix()
        }}
        dpr={[1, 1.5]}
        gl={{ antialias: true, alpha: true }}
        fallback={
          <div role="status">
            3D visualization unavailable.
          </div>
        }
      >

        <ambientLight intensity={1.2} />

        <directionalLight
          position={[4, 6, 3]}
          intensity={3.5}
        />

        <directionalLight
          position={[-4, 2, -3]}
          intensity={2}
        />

        <directionalLight
          position={[0, -3, 4]}
          intensity={0.7}
        />

        <Architecture
          {...props}
          reducedMotion={reducedMotion}
        />
      </Canvas>
    </div>
  )
}
