import { Canvas, useFrame } from '@react-three/fiber'
import { BufferGeometry, Float32BufferAttribute, ShaderMaterial, Color } from 'three'
import { useMemo, useEffect, useState } from 'react'

function Field({phase,reduced}:{phase:string;reduced:boolean}) {
 const geometry=useMemo(()=>{const g=new BufferGeometry();const p:number[]=[],s:number[]=[],t:number[]=[];for(let i=0;i<64;i++)for(let j=0;j<112;j++)for(const k of [j,j+1]){p.push(0,0,0);s.push((i+.5)/64);t.push(k/112)}g.setAttribute('position',new Float32BufferAttribute(p,3));g.setAttribute('seed',new Float32BufferAttribute(s,1));g.setAttribute('along',new Float32BufferAttribute(t,1));return g},[])
 const material=useMemo(()=>new ShaderMaterial({transparent:true,depthWrite:false,uniforms:{time:{value:0},tone:{value:new Color('#287456')}},vertexShader:`attribute float seed;attribute float along;uniform float time;varying float opacity;void main(){float z=2.0*along-1.0;float r=sqrt(max(0.0,1.0-z*z));float a=seed*6.2831853+2.4*z+0.65*sin(4.0*z+seed*12.56637+time*.45);vec3 p=vec3(r*cos(a),z,r*sin(a)); p*=1.0+0.055*sin(5.0*a+4.0*z+time*.5);float b=.38; p.xy=mat2(cos(b),-sin(b),sin(b),cos(b))*p.xy;float c=.45+time*.07;p.xz=mat2(cos(c),-sin(c),sin(c),cos(c))*p.xz;opacity=.07+.36*smoothstep(-.9,.9,p.z);gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.0);}`,fragmentShader:`uniform vec3 tone;varying float opacity;void main(){gl_FragColor=vec4(tone,opacity);}`}),[])
 useEffect(()=>()=>{geometry.dispose();material.dispose()},[geometry,material])
 useEffect(()=>{material.uniforms.tone.value.set(phase==='Awaiting approval'?'#9b793f':phase==='Review error'?'#a34b42':'#287456')},[phase,material])
 useFrame((_,dt)=>{if(!reduced)material.uniforms.time.value+=Math.min(dt,.05)*(phase==='Executing verification'?2:phase==='Awaiting approval'?.2:1)})
 return <lineSegments geometry={geometry} material={material} frustumCulled={false}/>
}

export default function IntelligenceOrb({phase}:{phase:string}) {
  const [reduced,setReduced]=useState(
    ()=>window.matchMedia('(prefers-reduced-motion: reduce)').matches
  )

  useEffect(()=>{
    const media=window.matchMedia('(prefers-reduced-motion: reduce)')
    const update=()=>setReduced(media.matches)
    media.addEventListener('change',update)
    return ()=>media.removeEventListener('change',update)
  },[])

  return <div className="veridian-orb">
    <Canvas
      camera={{position:[0,0,3.65],fov:38}}
      dpr={[1,1.5]}
      frameloop={reduced?'demand':'always'}
      fallback={<span>Visualization unavailable</span>}
    >
      <Field phase={phase} reduced={reduced}/>
    </Canvas>
    <div className="orb-caption">{phase}</div>
  </div>
}
