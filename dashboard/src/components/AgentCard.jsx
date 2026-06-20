import { useEffect, useState } from 'react'

const API = 'http://localhost:8000'

const TIER_CONFIG = {
  platinum: { label: 'Platinum', bg: 'bg-[#F0F0F0]', text: 'text-[#4A4A4A]' },
  gold:     { label: 'Gold',     bg: 'bg-[#FEF3C7]', text: 'text-[#92400E]' },
  green:    { label: 'Green',    bg: 'bg-[#D1FAE5]', text: 'text-[#065F46]' },
  business: { label: 'Business', bg: 'bg-[#E0E7FF]', text: 'text-[#3730A3]' },
}

const CATEGORY_ICON = {
  flights: '✈️', hotels: '🏨', dining: '🍽️', groceries: '🛒',
  retail: '🛍️', entertainment: '🎭', fuel: '⛽', transit: '🚇',
}

export default function AgentCard({ tx, onClose }) {
  const [detail, setDetail]   = useState(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!tx?.agent_id) return
    setDetail(null)
    setLoading(true)
    fetch(`${API}/agents/${tx.agent_id}`)
      .then(r => r.json())
      .then(d => { setDetail(d); setLoading(false) })
      .catch(() => setLoading(false))
  }, [tx?.agent_id])

  if (!tx) return null

  const tier       = TIER_CONFIG[tx.card_tier] || TIER_CONFIG.business
  const recentTxns = detail?.recent_transactions || []

  return (
    <div className="fixed inset-0 z-50 flex justify-end" onClick={onClose}>
      <div
        className="w-80 h-full bg-white border-l border-border overflow-y-auto animate-slide-right"
        onClick={e => e.stopPropagation()}
      >
        {/* Sticky header */}
        <div className="sticky top-0 bg-white border-b border-border px-5 py-4 flex items-start justify-between gap-3">
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-[0.15em] text-text-muted mb-0.5">
              Agent Profile
            </p>
            <h3 className="font-bold text-primary text-base leading-tight">{tx.agent_name}</h3>
          </div>
          <button
            onClick={onClose}
            className="w-7 h-7 rounded-full border border-border flex items-center justify-center text-text-muted hover:border-primary hover:text-primary transition-all duration-200 text-sm shrink-0 mt-0.5"
            aria-label="Close"
          >
            ×
          </button>
        </div>

        <div className="p-5">
          {/* Tier & persona */}
          <div className="flex items-center gap-2 mb-5">
            <span className={`text-[10px] font-bold px-2 py-1 rounded-md uppercase tracking-wider ${tier.bg} ${tier.text}`}>
              {tier.label}
            </span>
            <span className="text-text-muted text-xs capitalize">
              {tx.persona_type?.replace(/_/g, ' ')}
            </span>
          </div>

          {/* Latest transaction */}
          <div className="border-t border-border pt-4 mb-5">
            <p className="text-[10px] font-semibold uppercase tracking-[0.15em] text-text-muted mb-3">
              Latest Transaction
            </p>
            <div className="bg-surface-1 rounded-xl p-4 border border-border">
              <div className="font-semibold text-primary text-sm mb-2">
                {CATEGORY_ICON[tx.category] || '💳'} {tx.merchant}
              </div>
              <div className="font-black text-primary text-3xl tabular-nums leading-none">
                ₹{Number(tx.amount).toFixed(2)}
              </div>
              {tx.reasoning && (
                <div className="mt-3 pt-3 border-t border-border text-[11px] text-text-secondary leading-relaxed">
                  {tx.reasoning}
                </div>
              )}
            </div>
          </div>

          {/* Recent activity */}
          <div className="border-t border-border pt-4">
            <p className="text-[10px] font-semibold uppercase tracking-[0.15em] text-text-muted mb-3">
              Recent Activity
            </p>
            {loading && (
              <div className="text-text-muted text-xs py-3">Loading…</div>
            )}
            {!loading && recentTxns.length === 0 && (
              <div className="text-text-muted text-xs py-3">No recent history found.</div>
            )}
            <div className="space-y-0">
              {recentTxns.slice(0, 8).map((t, i) => (
                <div key={i} className="py-2 border-b border-border last:border-b-0 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5 text-text-secondary min-w-0">
                      <span className="shrink-0">{CATEGORY_ICON[t.category] || '💳'}</span>
                      <span className="truncate">{t.merchant}</span>
                      {t.decision_type === 'llm' && (
                        <span className="text-yellow-400 shrink-0">✨</span>
                      )}
                    </div>
                    <span className="text-primary font-semibold shrink-0 tabular-nums">
                      ₹{Number(t.amount).toFixed(0)}
                    </span>
                  </div>
                  {t.decision_type === 'llm' && t.reasoning && (
                    <div className="mt-1.5 text-[11px] text-text-secondary leading-relaxed pl-5">
                      {t.reasoning}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
