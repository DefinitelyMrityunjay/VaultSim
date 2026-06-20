import { useState, useEffect, useCallback } from 'react'

const API = 'http://localhost:8000'
const POLL_MS = 5000

const TIER_META = {
  platinum: { label: 'Platinum', accent: '#6B7280' },
  gold:     { label: 'Gold',     accent: '#D97706' },
  green:    { label: 'Green',    accent: '#059669' },
  business: { label: 'Business', accent: '#0A0A0A' },
}

function fmt(v) {
  if (!v) return '₹0'
  const n = Number(v)
  if (n >= 10_000_000) return `₹${(n / 10_000_000).toFixed(2)}Cr`
  if (n >= 100_000)    return `₹${(n / 100_000).toFixed(1)}L`
  if (n >= 1_000)      return `₹${(n / 1_000).toFixed(1)}K`
  return `₹${n.toFixed(0)}`
}

export default function CohortMetrics({ metricsVersion }) {
  const [cohort, setCohort] = useState({})

  const fetchData = useCallback(() => {
    fetch(`${API}/metrics/cohort`)
      .then(r => r.json())
      .then(rows => {
        const spend = {}
        rows.forEach(r => { spend[r.card_tier] = Number(r.total_spend) })
        setCohort(spend)
      })
      .catch(() => {})
  }, [])

  // Re-fetch whenever a metrics_update WebSocket message arrives.
  useEffect(() => { fetchData() }, [metricsVersion, fetchData])

  // 5-second polling fallback independent of WebSocket.
  useEffect(() => {
    const id = setInterval(fetchData, POLL_MS)
    return () => clearInterval(id)
  }, [fetchData])

  const tiers    = ['platinum', 'gold', 'green', 'business']
  const maxSpend = Math.max(...tiers.map(t => Number(cohort[t] || 0)), 1)

  return (
    <div className="space-y-4 stagger-children">
      {tiers.map(tier => {
        const meta  = TIER_META[tier]
        const spend = Number(cohort[tier] || 0)
        const pct   = Math.round((spend / maxSpend) * 100)

        return (
          <div key={tier} className="border-t border-border pt-3">
            <div className="flex items-center justify-between mb-2">
              <span className="text-[11px] font-bold uppercase tracking-[0.12em] text-text-secondary">
                {meta.label}
              </span>
              <span className="font-bold text-primary text-sm tabular-nums">{fmt(spend)}</span>
            </div>
            <div className="h-0.5 bg-surface-2 rounded-full overflow-hidden">
              <div
                className="h-full rounded-full transition-all duration-700 ease-out"
                style={{ width: `${pct}%`, backgroundColor: meta.accent }}
              />
            </div>
          </div>
        )
      })}
    </div>
  )
}
