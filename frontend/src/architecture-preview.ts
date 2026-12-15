import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js'

const canvas = document.querySelector<HTMLCanvasElement>('#scene')!
const container = document.querySelector<HTMLElement>('#architecture')!

const renderer = new THREE.WebGLRenderer({
  canvas,
  antialias: true,
  alpha: true,
})

renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75))
renderer.setClearColor(0x050505, 0)
renderer.toneMapping = THREE.ACESFilmicToneMapping
renderer.toneMappingExposure = 1.15

const scene = new THREE.Scene()

const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 100)
camera.position.set(3.8, 4.5, 19)

const controls = new OrbitControls(camera, canvas)
controls.target.set(0, 0.4, 0)
controls.enablePan = false
controls.enableDamping = true
controls.enableZoom = true
controls.minDistance = 12
controls.maxDistance = 28
controls.minAzimuthAngle = -0.65
controls.maxAzimuthAngle = 0.65
controls.minPolarAngle = 0.75
controls.maxPolarAngle = 1.48
controls.update()

const pmrem = new THREE.PMREMGenerator(renderer)
const room = new RoomEnvironment()
const environment = pmrem.fromScene(room, 0.04)
scene.environment = environment.texture
scene.environmentIntensity = 1.2
room.dispose()
pmrem.dispose()

scene.add(new THREE.AmbientLight(0xffffff, 0.7))

const key = new THREE.DirectionalLight(0xffffff, 3)
key.position.set(-5, 8, 7)
scene.add(key)

const rim = new THREE.DirectionalLight(0xffffff, 2)
rim.position.set(5, 4, -6)
scene.add(rim)

const graphite = new THREE.MeshPhysicalMaterial({
  color: 0x252729,
  metalness: 0.8,
  roughness: 0.28,
  clearcoat: 0.3,
})

const titanium = new THREE.MeshPhysicalMaterial({
  color: 0xb0b3b6,
  metalness: 0.95,
  roughness: 0.25,
})

const ceramic = new THREE.MeshStandardMaterial({
  color: 0x101214,
  metalness: 0.35,
  roughness: 0.5,
})

const glass = new THREE.MeshPhysicalMaterial({
  color: 0x777d82,
  metalness: 0.15,
  roughness: 0.12,
  transparent: true,
  opacity: 0.2,
  depthWrite: false,
})

const wireMaterial = new THREE.MeshStandardMaterial({
  color: 0x777b80,
  metalness: 0.85,
  roughness: 0.3,
})

const assembly = new THREE.Group()
scene.add(assembly)

type Part = {
  object: THREE.Object3D
  origin: THREE.Vector3
  offset: THREE.Vector3
}

type Module = {
  group: THREE.Group
  name: string
  description: string
  parts: Part[]
}

const modules: Module[] = []

function box(
  parent: THREE.Group,
  size: [number, number, number],
  position: [number, number, number],
  material: THREE.Material,
  radius = 0.025,
) {
  const mesh = new THREE.Mesh(
    new RoundedBoxGeometry(...size, 2, radius),
    material,
  )
  mesh.position.set(...position)
  parent.add(mesh)
  return mesh
}

function part(
  module: Module,
  object: THREE.Object3D,
  offset: [number, number, number],
) {
  module.parts.push({
    object,
    origin: object.position.clone(),
    offset: new THREE.Vector3(...offset),
  })
}

function createModule(
  name: string,
  description: string,
  x: number,
) {
  const group = new THREE.Group()
  group.position.x = x
  assembly.add(group)

  const module: Module = {
    group,
    name,
    description,
    parts: [],
  }

  modules.push(module)
  return module
}

function rails(group: THREE.Group, width: number, height: number) {
  for (const x of [-width / 2, width / 2]) {
    for (const z of [-0.58, 0.58]) {
      box(group, [0.055, height, 0.055],
        [x, 0, z], titanium, 0.01)
    }
  }
}

/* 01 — Evidence: layered source records */

const evidence = createModule(
  'Evidence',
  'Telemetry, documents and registry records.',
  -6.2,
)

for (let i = 0; i < 7; i++) {
  const y = (i - 3) * 0.21

  const layer = box(
    evidence.group,
    [1.45, 0.095, 1.2],
    [0, y, 0],
    i % 2 === 0 ? titanium : graphite,
  )

  part(evidence, layer, [0, (i - 3) * 0.18, 0])

  for (let j = 0; j < 4; j++) {
    const trace = box(
      evidence.group,
      [0.7 - j * 0.1, 0.012, 0.025],
      [-0.12, y + 0.055, -0.32 + j * 0.18],
      ceramic,
      0.003,
    )

    part(evidence, trace, [0, (i - 3) * 0.18, 0])
  }
}

/* 02 — Ingestion: structured processing channels */

const ingestion = createModule(
  'Ingestion',
  'Schema validation, normalization and provenance.',
  -3.2,
)

rails(ingestion.group, 1.55, 2.0)

for (let i = 0; i < 5; i++) {
  const layer = new THREE.Group()
  layer.position.y = (i - 2) * 0.38
  ingestion.group.add(layer)

  box(layer, [1.65, 0.12, 1.35], [0, 0, 0], graphite)

  for (let j = 0; j < 9; j++) {
    box(layer, [0.055, 0.11, 1.02],
      [-0.65 + j * 0.16, 0.1, 0],
      titanium, 0.008)
  }

  part(ingestion, layer, [0, (i - 2) * 0.22, 0])
}

/* 03 — Intelligence: central computational assembly */

const intelligence = createModule(
  'Intelligence',
  'Emissions calculations, anomaly detection, ML and NLP.',
  0,
)

for (let i = 0; i < 3; i++) {
  const board = new THREE.Group()
  board.position.y = (i - 1) * 0.78
  intelligence.group.add(board)

  box(board, [2.25, 0.14, 1.85], [0, 0, 0], graphite)

  box(board, [0.85, 0.2, 0.85],
    [0, 0.17, 0], titanium)

  box(board, [0.65, 0.04, 0.65],
    [0, 0.29, 0], ceramic)

  for (const side of [-1, 1]) {
    for (let j = 0; j < 8; j++) {
      box(board, [0.34, 0.025, 0.035],
        [side * 0.73, 0.09, -0.55 + j * 0.15],
        titanium, 0.004)
    }

    for (let j = 0; j < 3; j++) {
      box(board, [0.35, 0.13, 0.23],
        [side * 0.85, 0.13, -0.55 + j * 0.55],
        ceramic)
    }
  }

  part(intelligence, board, [0, (i - 1) * 0.55, 0])
}

const intelligenceCover = box(
  intelligence.group,
  [2.3, 0.055, 1.9],
  [0, 1.25, 0],
  glass,
)

part(intelligence, intelligenceCover, [0, 0.9, 0])

/* 04 — Verification: distributed evidence and ledger */

const verification = createModule(
  'Verification',
  'Cryptographic integrity, carbon ledger and independent assurance.',
  3.3,
)

for (let i = 0; i < 3; i++) {
  const unit = new THREE.Group()
  unit.position.set(0, (i - 1) * 0.66, 0)
  verification.group.add(unit)

  box(unit, [1.75, 0.42, 1.35],
    [0, 0, 0], graphite)

  box(unit, [1.62, 0.045, 1.22],
    [0, 0.23, 0], titanium)

  box(unit, [1.5, 0.2, 0.045],
    [0, 0, 0.69], ceramic)

  for (let j = 0; j < 6; j++) {
    box(unit, [0.11, 0.04, 0.02],
      [-0.55 + j * 0.19, 0, 0.72],
      titanium, 0.005)
  }

  part(verification, unit, [0, (i - 1) * 0.45, 0])
}

/* 05 — Disclosure: assembled evidence record */

const disclosure = createModule(
  'Disclosure',
  'Evidence-backed reporting and regulatory assessment.',
  6.2,
)

for (let i = 0; i < 5; i++) {
  const sheet = new THREE.Group()
  sheet.position.set(0, (i - 2) * 0.19, 0)
  disclosure.group.add(sheet)

  box(sheet, [1.35, 0.075, 1.2],
    [0, 0, 0], i === 4 ? titanium : graphite)

  for (let j = 0; j < 5; j++) {
    box(sheet, [0.8 - j * 0.06, 0.012, 0.025],
      [-0.1, 0.045, -0.38 + j * 0.18],
      ceramic, 0.003)
  }

  part(disclosure, sheet, [0, (i - 2) * 0.2, 0])
}

/* Directional pathways — no motherboard substrate */

for (let i = 0; i < modules.length - 1; i++) {
  const a = modules[i].group.position.x + 0.85
  const b = modules[i + 1].group.position.x - 0.85

  for (let j = 0; j < 3; j++) {
    const z = (j - 1) * 0.19

    const path = new THREE.CatmullRomCurve3([
      new THREE.Vector3(a, 0, z),
      new THREE.Vector3(a + 0.18, -0.22, z),
      new THREE.Vector3(b - 0.18, -0.22, z),
      new THREE.Vector3(b, 0, z),
    ])

    assembly.add(new THREE.Mesh(
      new THREE.TubeGeometry(path, 24, 0.016, 6, false),
      wireMaterial,
    ))
  }

  const arrow = new THREE.Mesh(
    new THREE.ConeGeometry(0.065, 0.15, 4),
    titanium,
  )

  arrow.rotation.z = -Math.PI / 2
  arrow.position.set((a + b) / 2, -0.22, 0)
  assembly.add(arrow)
}

/* Fixed, non-overlapping workflow navigation */

const navigation = document.createElement('div')
navigation.className = 'workflow-navigation'

const detail = document.createElement('div')
detail.className = 'workflow-detail'
detail.textContent = 'Select a stage to inspect its architecture.'

container.after(navigation)
navigation.after(detail)

let selected = -1

function selectModule(index: number) {
  selected = selected === index ? -1 : index

  Array.from(navigation.children).forEach((button, i) => {
    button.classList.toggle('active', selected === i)
    button.setAttribute('aria-pressed', String(selected === i))
  })

  detail.textContent = selected === -1
    ? 'Select a stage to inspect its architecture.'
    : modules[selected].description
}

modules.forEach((module, i) => {
  const button = document.createElement('button')
  button.textContent = module.name
  button.setAttribute('aria-pressed', 'false')
  button.onclick = () => selectModule(i)
  navigation.appendChild(button)
})

/* Direct component selection */

const raycaster = new THREE.Raycaster()
const pointer = new THREE.Vector2()

let startX = 0
let startY = 0

canvas.addEventListener('pointerdown', event => {
  startX = event.clientX
  startY = event.clientY
})

canvas.addEventListener('pointerup', event => {
  if (Math.hypot(
    event.clientX - startX,
    event.clientY - startY,
  ) > 5) return

  const rect = canvas.getBoundingClientRect()

  pointer.set(
    ((event.clientX - rect.left) / rect.width) * 2 - 1,
    -((event.clientY - rect.top) / rect.height) * 2 + 1,
  )

  raycaster.setFromCamera(pointer, camera)

  const hits = raycaster.intersectObjects(
    modules.map(m => m.group),
    true,
  )

  if (!hits.length) return

  let object: THREE.Object3D | null = hits[0].object

  while (object) {
    const index = modules.findIndex(m => m.group === object)

    if (index !== -1) {
      selectModule(index)
      return
    }

    object = object.parent
  }
})

const reducedMotion = matchMedia(
  '(prefers-reduced-motion: reduce)',
)

const resize = () => {
  const { width, height } = container.getBoundingClientRect()

  renderer.setSize(width, height, false)

  camera.aspect = width / Math.max(height, 1)

  const horizontalFov = 2 * Math.atan(
    Math.tan(THREE.MathUtils.degToRad(camera.fov / 2))
    * camera.aspect,
  )

  const distance = Math.max(
    12,
    8.3 / Math.tan(horizontalFov / 2),
  )

  camera.position
    .sub(controls.target)
    .normalize()
    .multiplyScalar(distance)
    .add(controls.target)

  controls.maxDistance = Math.max(28, distance * 1.5)
  camera.updateProjectionMatrix()
  controls.update()
}

new ResizeObserver(resize).observe(container)
resize()

const clock = new THREE.Clock()

renderer.setAnimationLoop(() => {
  const time = clock.getElapsedTime()

  assembly.rotation.y = reducedMotion.matches
    ? 0
    : Math.sin(time * 0.22) * 0.055

  modules.forEach((module, index) => {
    module.parts.forEach(part => {
      const target = part.origin.clone()

      if (selected === index) target.add(part.offset)

      if (reducedMotion.matches) {
        part.object.position.copy(target)
      } else {
        part.object.position.lerp(target, 0.075)
      }
    })
  })

  controls.update()
  renderer.render(scene, camera)
})
