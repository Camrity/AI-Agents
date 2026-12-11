import { useAccount } from '../utils/account.js'
import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { getMailUpdates } from '../api/client.js'
import { getCurrentUserId } from '../utils/currentUser.js'

/** Surface recruiting notifications while the candidate is on another dashboard page. */
export default function WorkspaceUnread() {
  const { pathname } = useLocation()
  const userId = getCurrentUserId()
  const { user, grants } = useAccount()
  const connected = user ? grants?.mail : Boolean(sessionStorage.getItem(`camrity_workspace_${userId}`))
  const [badge, setBadge] = useState(null)
  useEffect(() => {
    if (!userId || !connected) return
    let active = true
    let timer
    async function check() {
      try {
        const { unread } = await getMailUpdates(userId, null, 1)
        if (active) setBadge({ userId, unread })
      } catch {
        // Navigation remains usable while the API is offline. Retry on the next poll.
      } finally {
        if (active) timer = setTimeout(check, 30000)
      }
    }
    check()
    return () => { active = false; clearTimeout(timer) }
  }, [userId, pathname, connected])
  if (!connected || !badge || badge.userId !== userId || !badge.unread) return null
  return <span className="workspace-unread" aria-label={`${badge.unread} unread recruiting updates`}>{badge.unread}</span>
}
