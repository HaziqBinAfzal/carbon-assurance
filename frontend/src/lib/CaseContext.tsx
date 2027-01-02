import { createContext, useContext, useState } from 'react'
import type { ReactNode } from 'react'
import { emptyCase, processEvidence, message } from './workflow'
import type { Case, Obj } from './workflow'
type State={data:Case;busy:boolean;status:string;error:string;upload:(f:File[])=>Promise<void>;updateAnchor:(id:string,anchor:Obj)=>void}
const Context=createContext<State|null>(null)
export function CaseProvider({children}:{children:ReactNode}){
 const [data,setData]=useState(emptyCase),[busy,setBusy]=useState(false),[status,setStatus]=useState(''),[error,setError]=useState('')
 async function upload(f:File[]){if(busy)return;setBusy(true);setError('');setData(emptyCase());try{setData(await processEvidence(f,(s,c)=>{setStatus(s);setData({...c,files:[...c.files],notes:[...c.notes],reports:[...c.reports]})}))}catch(e){setError(message(e));setStatus('Processing stopped')}finally{setBusy(false)}}
 function updateAnchor(id:string,anchor:Obj){setData(c=>({...c,files:c.files.map(f=>f.evidence.id===id?{...f,anchor}:f)}))}
 return <Context.Provider value={{data,busy,status,error,upload,updateAnchor}}>{children}</Context.Provider>
}
export function useCase(){const c=useContext(Context);if(!c)throw Error('Missing case provider');return c}
