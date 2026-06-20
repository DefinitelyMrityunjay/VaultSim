import { useEffect, useRef, useState } from 'react'

export function useCountUp(target, duration = 400) {
  const [value, setValue] = useState(0)
  const prevRef = useRef(0)
  const rafRef  = useRef(null)

  useEffect(() => {
    const from = prevRef.current
    const to   = target
    if (from === to) return

    const startTime = performance.now()
    cancelAnimationFrame(rafRef.current)

    const tick = (now) => {
      const elapsed  = now - startTime
      const progress = Math.min(elapsed / duration, 1)
      const eased    = 1 - Math.pow(1 - progress, 3)
      setValue(Math.round(from + (to - from) * eased))
      if (progress < 1) {
        rafRef.current = requestAnimationFrame(tick)
      } else {
        prevRef.current = to
      }
    }

    rafRef.current = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(rafRef.current)
  }, [target, duration])

  return value
}
