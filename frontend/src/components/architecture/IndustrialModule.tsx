import { RoundedBox, Edges } from '@react-three/drei'
import type { WorkflowNode } from './topology'

export default function IndustrialModule({
  node,
  selected,
  onSelect,
}: {
  node: WorkflowNode
  selected: boolean
  onSelect: () => void
}) {
  const [w, h, d] = node.dimensions

  return (
    <group
      position={node.position}
      onClick={event => {
        event.stopPropagation()
        onSelect()
      }}
    >
      {/* Structural substrate */}
      <RoundedBox
        args={[w + 0.12, 0.1, d + 0.12]}
        radius={0.025}
        position={[0, 0.08, 0]}
      >
        <meshStandardMaterial
          color="#24282b"
          metalness={0.7}
          roughness={0.45}
        />
        <Edges color="#666666" />
      </RoundedBox>

      {/* Main graphite enclosure */}
      <RoundedBox
        args={[w, h, d]}
        radius={0.035}
        position={[0, h / 2 + 0.15, 0]}
      >
        <meshStandardMaterial
          color={selected ? '#666b70' : '#303438'}
          metalness={0.8}
          roughness={0.32}
        />
        <Edges
          color={selected ? '#ffffff' : '#777b80'}
        />
      </RoundedBox>

      {/* Machined top surface */}
      <RoundedBox
        args={[w * 0.88, 0.045, d * 0.86]}
        radius={0.015}
        position={[0, h + 0.18, 0]}
      >
        <meshStandardMaterial
          color="#8b9095"
          metalness={0.92}
          roughness={0.24}
        />
      </RoundedBox>

      {/* Precision-machined surface channels */}
      {Array.from({ length: 12 }, (_, i) => (
        <mesh
          key={i}
          position={[
            (i / 11 - 0.5) * w * 0.72,
            h + 0.21,
            0,
          ]}
        >
          <boxGeometry
            args={[0.018, 0.018, d * 0.7]}
          />
          <meshStandardMaterial
            color="#222629"
            metalness={0.65}
            roughness={0.4}
          />
        </mesh>
      ))}

      {/* Corner fasteners */}
      {[-1, 1].flatMap(x =>
        [-1, 1].map(z => (
          <mesh
            key={`${x}-${z}`}
            position={[
              x * w * 0.42,
              h + 0.215,
              z * d * 0.4,
            ]}
          >
            <cylinderGeometry
              args={[0.038, 0.038, 0.025, 12]}
            />
            <meshStandardMaterial
              color="#c4c7ca"
              metalness={0.9}
              roughness={0.25}
            />
          </mesh>
        ))
      )}

      {/* Interface connector pins */}
      {Array.from({ length: 14 }, (_, i) => (
        <mesh
          key={i}
          position={[
            (i / 13 - 0.5) * w * 0.8,
            0.16,
            d / 2 + 0.045,
          ]}
        >
          <boxGeometry
            args={[0.035, 0.06, 0.12]}
          />
          <meshStandardMaterial
            color="#b6b9bc"
            metalness={0.85}
            roughness={0.28}
          />
        </mesh>
      ))}
    </group>
  )
}
