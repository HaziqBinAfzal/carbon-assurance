import { createContext, useContext } from 'react'
export type Profile = {
  id: string
  email: string
  full_name?: string
  role: string
}
export const Session = createContext<Profile | null>(null)
export function useProfile() {
  return useContext(Session)
}
