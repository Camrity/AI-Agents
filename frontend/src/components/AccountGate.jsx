import { useCallback, useEffect, useState } from 'react'
import { googleStart, logout, readSession } from '../api/client.js'
import { AccountContext } from '../utils/account.js'
import { clearCurrentUserId, setCurrentUserId } from '../utils/currentUser.js'

export default function AccountGate({ children }) {
  const [session, setSession] = useState(null)
  const [error, setError] = useState('')
  const refresh = useCallback(async () => {
    const next = await readSession()
    if (next.mode === 'google') setCurrentUserId(next.user?.id)
    setSession(next)
    setError('')
  }, [])
  useEffect(() => {
    const reload = () => refresh().catch((err) => setError(err.message))
    reload()
    window.addEventListener('camrity-session-expired', reload)
    return () => window.removeEventListener('camrity-session-expired', reload)
  }, [refresh])
  async function signOut() {
    try {
      await logout()
      clearCurrentUserId()
      setSession({ mode: 'google', user: null })
    } catch (err) {
      setError(err.message)
    }
  }
  if (error)
    return (
      <main className="account-entry">
        <h1>Account unavailable</h1>
        <p role="alert">{error}</p>
        <button
          className="btn btn--primary"
          onClick={() => refresh().catch((err) => setError(err.message))}
        >
          Try again
        </button>
      </main>
    )
  if (!session)
    return (
      <main className="account-entry" role="status">
        Opening Camrity…
      </main>
    )
  if (session.mode === 'google' && !session.user)
    return (
      <main className="account-entry">
        <p className="account-brand">Camrity</p>
        <h1>Your preparation workspace</h1>
        <p>Keep your coding practice, interview notes and job applications together.</p>
        {new URLSearchParams(location.search).has('connection') && (
          <p role="alert">Google sign-in did not finish. Try again with your Camrity account.</p>
        )}
        <a className="btn btn--primary" href={googleStart('login')}>
          Continue with Google
        </a>
        <small>Connect Sheets and Gmail separately when you need them.</small>
      </main>
    )
  return (
    <AccountContext.Provider value={{ ...session, refresh, signOut }}>
      {children}
    </AccountContext.Provider>
  )
}
