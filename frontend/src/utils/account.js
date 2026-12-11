import { createContext, useContext } from 'react'

export const AccountContext = createContext({ mode: 'local', user: null })
export function useAccount() {
  return useContext(AccountContext)
}
