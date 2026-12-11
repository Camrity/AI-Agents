const USER_ID_KEY = 'camrity_user_id'
const LEGACY_USER_ID_KEY = 'ai_jobs_automation_user_id'

function parseUserId(value) {
  if (!/^\d+$/.test(String(value ?? ''))) return null
  const id = Number(value)
  return Number.isSafeInteger(id) && id > 0 ? id : null
}

export function setCurrentUserId(userId) {
  const id = parseUserId(userId)
  if (id === null) {
    clearCurrentUserId()
    return
  }
  localStorage.setItem(USER_ID_KEY, String(id))
  localStorage.removeItem(LEGACY_USER_ID_KEY)
}

export function getCurrentUserId() {
  const current = localStorage.getItem(USER_ID_KEY)
  if (current !== null) return parseUserId(current)

  const legacyId = parseUserId(localStorage.getItem(LEGACY_USER_ID_KEY))
  if (legacyId !== null) setCurrentUserId(legacyId)
  return legacyId
}

export function clearCurrentUserId() {
  localStorage.removeItem(USER_ID_KEY)
  localStorage.removeItem(LEGACY_USER_ID_KEY)
}
