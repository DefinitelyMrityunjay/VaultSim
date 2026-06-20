const API = 'http://localhost:8000'

const EVENTS = [
  { id: 'recession',         label: 'Recession',          desc: 'Consumer spending contraction'   },
  { id: 'boom',              label: 'Economic Boom',       desc: 'Surge in consumer confidence'    },
  { id: 'holiday_season',    label: 'Holiday Season',      desc: 'Retail & travel spike'           },
  { id: 'competitor_launch', label: 'Competitor Launch',   desc: 'Elevated churn risk'             },
  { id: 'bonus_season',      label: 'Bonus Season',        desc: 'Luxury & travel surge'           },
  { id: 'travel_surge',      label: 'Travel Surge',        desc: 'Flights & hotels spiking'        },
]

export default function ScenarioPanel({ activeEvents }) {
  async function trigger(eventId) {
    try {
      const res = await fetch(`${API}/world/event`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ event_type: eventId }),
      })
      if (!res.ok) console.error('Event trigger failed', await res.text())
    } catch (e) {
      console.error(e)
    }
  }

  return (
    <div className="-mx-5 stagger-children">
      {EVENTS.map(ev => {
        const isActive = activeEvents.includes(ev.id)
        return (
          <button
            key={ev.id}
            onClick={() => trigger(ev.id)}
            className={`
              w-full flex items-center justify-between gap-4
              px-5 py-3 border-t border-border text-left
              transition-colors duration-200 group
              ${isActive ? 'bg-surface-1' : 'hover:bg-surface-1'}
            `}
          >
            <div className="flex items-center gap-3 min-w-0">
              <span className={`w-1.5 h-1.5 rounded-full shrink-0 transition-colors duration-300 ${
                isActive ? 'bg-primary animate-pulse-dot' : 'bg-border-strong group-hover:bg-text-muted'
              }`} />
              <div className="min-w-0">
                <div className={`text-[11px] font-bold uppercase tracking-[0.1em] leading-none ${
                  isActive ? 'text-primary' : 'text-text-secondary group-hover:text-primary'
                }`}>
                  {ev.label}
                </div>
                <div className="text-[10px] text-text-muted mt-1 leading-none">{ev.desc}</div>
              </div>
            </div>

            <span className={`text-[10px] font-semibold uppercase tracking-widest shrink-0 transition-colors duration-200 ${
              isActive
                ? 'text-primary'
                : 'text-text-muted group-hover:text-text-secondary'
            }`}>
              {isActive ? 'Active' : 'Trigger'}
            </span>
          </button>
        )
      })}
      <div className="border-t border-border" />
    </div>
  )
}
