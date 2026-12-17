import { useState } from 'react'

export function usePreference(key: string, fallback = false) {
  const [value, update] = useState(() => {
    try {
      return (localStorage.getItem(key) ?? String(fallback)) === 'true'
    } catch {
      return fallback
    }
  })
  const change = (next: boolean) => {
    update(next)
    try {
      localStorage.setItem(key, String(next))
    } catch {
      /* Session-only on restricted browsers. */
    }
  }
  return [value, change] as const
}
