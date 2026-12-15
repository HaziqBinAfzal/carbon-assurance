import { Canvas } from '@react-three/fiber'
import {
  Environment,
  Lightformer,
  OrbitControls,
  Line,
  Html,
  RoundedBox,
} from '@react-three/drei'
import { useEffect, useState } from 'react'
import IndustrialModule from './IndustrialModule'
import { nodes, connections } from './topology'
import type { Position } from './topology'
import type { EngineId } from '../../core/engines'

type Props = {
  selected?: EngineId | null
  onSelect?: (id: EngineId) => void
}

function Pathways() {
  return (
    <group>
      {connections.map(([from, to]) => {
        const source = nodes.find(n => n.id === from)
        const target = nodes.find(n => n.id === to)

        if (!source || !target) return null

        const [sx, , sz] = source.position
        const [tx, , tz] = target.position

        const startZ = sz + source.dimensions[2] / 2
        const endZ = tz - target.dimensions[2] / 2
        const middleZ = (startZ + endZ) / 2

        const points: Position[] = [
          [sx, 0.16, startZ],
          [sx, 0.16, middleZ],
          [tx, 0.16, middleZ],
          [tx, 0.16, endZ],
        ]

        return (
          <group key={`${from}-${to}`}>
            <Line
              points={points}
              color="#737b82"
              lineWidth={2}
            />

            <Line
              points={points.map(
                ([x, y, z]): Position =>
                  [x + 0.065, y, z]
              )}
              color="#343b41"
              lineWidth={1}
            />

            <mesh
              position={[tx, 0.19, endZ - 0.13]}
              rotation={[-Math.PI / 2, 0, 0]}
            >
              <coneGeometry args={[0.065, 0.17, 3]} />
              <meshBasicMaterial color="#b4b8bc" />
            </mesh>
          </group>
        )
      })}
    </group>
  )
}

function Substrate() {
  return (
    <group>
      <RoundedBox
        args={[11.2, 0.12, 10.2]}
        radius={0.045}
        position={[-0.1, -0.13, 0.45]}
      >
        <meshStandardMaterial
          color="#151719"
          metalness={0.55}
          roughness={0.6}
        />
      </RoundedBox>

      {Array.from({ length: 21 }, (_, i) => (
        <Line
          key={`horizontal-${i}`}
          points={[
            [-5.55, -0.065, i * 0.48 - 4.35],
            [5.35, -0.065, i * 0.48 - 4.35],
          ]}
          color="#272a2d"
          lineWidth={0.5}
        />
      ))}

      {Array.from({ length: 23 }, (_, i) => (
        <Line
          key={`vertical-${i}`}
          points={[
            [i * 0.48 - 5.4, -0.065, -4.55],
            [i * 0.48 - 5.4, -0.065, 5.45],
          ]}
          color="#272a2d"
          lineWidth={0.5}
        />
      ))}
    </group>
  )
}

function Assembly({ selected, onSelect }: Props) {
  return (
    <group>
      <Substrate />
      <Pathways />

      {nodes.map(node => (
        <group key={node.id}>
          <IndustrialModule
            node={node}
            selected={
              Boolean(node.engine) &&
              selected === node.engine
            }
            onSelect={() => {
              if (node.engine) onSelect?.(node.engine)
            }}
          />

          <Html
            position={[
              node.position[0],
              node.dimensions[1] + 0.65,
              node.position[2],
            ]}
            center
            zIndexRange={[10, 0]}
            style={{ pointerEvents: 'none' }}
          >
            <div
              style={{
                whiteSpace: 'nowrap',
                textAlign: 'center',
                padding: '5px 8px',
                background: 'rgba(8,8,8,.92)',
                border: '1px solid #343434',
                borderRadius: 3,
                fontSize: 10,
                fontWeight: 500,
                color: '#dedede',
                letterSpacing: '.02em',
              }}
            >
              {node.label}

              <div
                style={{
                  fontSize: 8,
                  color: '#929292',
                  marginTop: 3,
                }}
              >
                {node.technology}
              </div>
            </div>
          </Html>
        </group>
      ))}
    </group>
  )
}

export default function WorkflowScene(props: Props) {
  const [reducedMotion, setReducedMotion] = useState(
    () => window.matchMedia(
      '(prefers-reduced-motion: reduce)'
    ).matches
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
        dpr={[1, 1.5]}
        camera={{
          position: [11, 15, 17],
          fov: 37,
          near: 0.1,
          far: 100,
        }}
        gl={{ antialias: true, alpha: true }}
        onCreated={({ camera }) => {
          camera.lookAt(0, 0, 0.5)
          camera.updateProjectionMatrix()
        }}
        fallback={
          <div role="status">
            WebGL visualization unavailable.
          </div>
        }
      >
        <ambientLight intensity={0.8} />

        <directionalLight
          position={[5, 10, 6]}
          intensity={3}
        />

        <directionalLight
          position={[-6, 5, -5]}
          intensity={1.5}
        />

        <Environment resolution={128}>
          <Lightformer
            intensity={3}
            position={[0, 8, 0]}
            rotation={[Math.PI / 2, 0, 0]}
            scale={[12, 6, 1]}
          />

          <Lightformer
            intensity={2}
            position={[-8, 3, 0]}
            rotation={[0, Math.PI / 2, 0]}
            scale={[8, 4, 1]}
          />

          <Lightformer
            intensity={1.5}
            position={[8, 4, 3]}
            rotation={[0, -Math.PI / 2, 0]}
            scale={[8, 3, 1]}
          />
        </Environment>

        <Assembly {...props} />

        <OrbitControls
          makeDefault
          target={[0, 0, 0.5]}
          enablePan={false}
          enableZoom
          enableDamping={!reducedMotion}
          autoRotate={!reducedMotion}
          autoRotateSpeed={0.22}
          minDistance={13}
          maxDistance={32}
          minPolarAngle={0.25}
          maxPolarAngle={Math.PI / 2.3}
        />
      </Canvas>
    </div>
  )
}
