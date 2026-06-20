import { useState } from 'react'

const TIER_CONFIG = {
  platinum: { bg: 'bg-[#F0F0F0]', text: 'text-[#4A4A4A]', label: 'PLAT' },
  gold:     { bg: 'bg-[#FEF3C7]', text: 'text-[#92400E]', label: 'GOLD' },
  green:    { bg: 'bg-[#D1FAE5]', text: 'text-[#065F46]', label: 'GRN'  },
  business: { bg: 'bg-[#E0E7FF]', text: 'text-[#3730A3]', label: 'BIZ'  },
}

const EMOTION_EMOJI = {
  excited: '🎉', content: '😊', anxious: '😰',
  reluctant: '😒', impulsive: '⚡', calculated: '🧮',
}

const CATEGORY_ICON = {
  flights: '✈️', hotels: '🏨', dining: '🍽️', groceries: '🛒',
  retail: '🛍️', entertainment: '🎭', fuel: '⛽', transit: '🚇',
}

function timeAgo(ts) {
  const s = Math.floor((Date.now() - ts) / 1000)
  if (s < 5)  return 'just now'
  if (s < 60) return `${s}s ago`
  return `${Math.floor(s / 60)}m ago`
}

export default function LiveFeed({ transactions, categoryFilter, onAgentClick }) {
  const [tooltip, setTooltip] = useState(null)

  const filtered = categoryFilter
    ? transactions.filter(t => t.category === categoryFilter)
    : transactions

  return (
    <div className="flex flex-col gap-1.5 overflow-y-auto max-h-[calc(100vh-400px)] pr-1">
      {filtered.length === 0 && (
        <div className="text-center text-text-muted py-12 text-sm">
          Waiting for transactions…
        </div>
      )}
      {filtered.map((tx, i) => {
        const tier  = TIER_CONFIG[tx.card_tier] || TIER_CONFIG.green
        const isLLM = tx.decision_type === 'llm'
        return (
          <div
            key={tx.transaction_id || i}
            className="animate-slide-down bg-surface-1 rounded-xl p-3 cursor-pointer hover:bg-surface-2 transition-all duration-200 border border-transparent hover:border-border hover:scale-[1.01] group"
            onClick={() => onAgentClick && onAgentClick(tx)}
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 min-w-0">
                <span className={`${tier.bg} ${tier.text} text-[9px] font-bold px-1.5 py-0.5 rounded-md shrink-0 tracking-wider`}>
                  {tier.label}
                </span>
                <span className="font-semibold text-primary truncate text-sm">
                  {tx.agent_name}
                </span>
                {isLLM && (
                  <span
                    className="text-yellow-500 cursor-help shrink-0 text-xs"
                    onMouseEnter={() => setTooltip({ id: tx.transaction_id, text: tx.reasoning })}
                    onMouseLeave={() => setTooltip(null)}
                  >
                    ✨
                  </span>
                )}
              </div>
              <span className="font-bold text-primary text-sm shrink-0 tabular-nums">
                ₹{Number(tx.amount || 0).toFixed(2)}
              </span>
            </div>

            <div className="flex items-center justify-between mt-1.5 gap-2">
              <div className="flex items-center gap-1.5 text-text-secondary text-xs min-w-0">
                <span className="shrink-0">{CATEGORY_ICON[tx.category] || '💳'}</span>
                <span className="truncate">{tx.merchant}</span>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <span className="text-xs">{EMOTION_EMOJI[tx.emotional_state] || ''}</span>
                <span className="text-text-muted text-[11px]">{timeAgo(tx._receivedAt)}</span>
              </div>
            </div>

            {isLLM && tooltip?.id === tx.transaction_id && tx.reasoning && (
              <div className="mt-2 text-[11px] text-text-secondary bg-white rounded-lg p-2.5 border border-border leading-relaxed">
                {tx.reasoning}
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}
