import { useEffect, useRef, useState } from 'react'
import type { Camera } from './projection'

const DURATION = 520

/**
 * Ease towards a new view so a turn or tilt reads as the same model moving, not as
 * a different picture. Jumps straight there when reduced motion is requested.
 */
export function useCamera({ yaw, elevation, zoom, x, y }: Camera, opening?: Camera): Camera {
  const [camera, setCamera] = useState<Camera>(opening ?? { yaw, elevation, zoom, x, y })
  const latest = useRef(camera)
  useEffect(() => {
    const from = latest.current
    const to: Camera = { yaw, elevation, zoom, x, y }
    const show = (next: Camera) => {
      latest.current = next
      setCamera(next)
    }
    const keys = Object.keys(to) as (keyof Camera)[]
    if (keys.every((key) => from[key] === to[key])) return
    let frame = requestAnimationFrame(function first(start) {
      if (matchMedia('(prefers-reduced-motion: reduce)').matches) return show(to)
      const step = (now: number) => {
        const t = Math.min(1, (now - start) / DURATION)
        const eased = 1 - (1 - t) ** 3
        if (t === 1) return show(to)
        show(
          Object.fromEntries(
            keys.map((key) => [key, from[key] + (to[key] - from[key]) * eased]),
          ) as unknown as Camera,
        )
        frame = requestAnimationFrame(step)
      }
      frame = requestAnimationFrame(step)
    })
    return () => cancelAnimationFrame(frame)
  }, [yaw, elevation, zoom, x, y])
  return camera
}
