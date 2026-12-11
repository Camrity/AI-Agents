import { describe, it, expect, beforeEach } from 'vitest'
import { setCurrentUserId, getCurrentUserId, clearCurrentUserId } from './currentUser.js'

describe('currentUser identity helper', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('returns null when nothing has been stored', () => {
    expect(getCurrentUserId()).toBeNull()
  })

  it('round-trips an id set via setCurrentUserId', () => {
    setCurrentUserId(42)
    expect(getCurrentUserId()).toBe(42)
  })

  it('migrates the previous dashboard profile id', () => {
    localStorage.setItem('ai_jobs_automation_user_id', '7')
    expect(getCurrentUserId()).toBe(7)
    expect(localStorage.getItem('camrity_user_id')).toBe('7')
    expect(localStorage.getItem('ai_jobs_automation_user_id')).toBeNull()
  })

  it('returns null for invalid stored values', () => {
    localStorage.setItem('ai_jobs_automation_user_id', 'abc')
    expect(getCurrentUserId()).toBeNull()
    localStorage.setItem('ai_jobs_automation_user_id', '-3')
    expect(getCurrentUserId()).toBeNull()
    localStorage.setItem('camrity_user_id', '3xyz')
    expect(getCurrentUserId()).toBeNull()
  })

  it('clears the stored id', () => {
    setCurrentUserId(42)
    clearCurrentUserId()
    expect(getCurrentUserId()).toBeNull()
  })

  it('ignores null/NaN input to setCurrentUserId', () => {
    setCurrentUserId(null)
    expect(getCurrentUserId()).toBeNull()
  })
})
