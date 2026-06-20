import { useState, useEffect } from 'react'
import { useWebSocket } from './hooks/useWebSocket'
import LiveFeed from './components/LiveFeed'
import SpendHeatmap from './components/SpendHeatmap'
import CohortMetrics from './components/CohortMetrics'
import ScenarioPanel from './components/ScenarioPanel'
import SimulationControls from './components/SimulationControls'
import AgentCard from './components/AgentCard'
import { useCountUp } from './hooks/useCountUp'

const EVENT_BANNER = {
  recession:         'Recession Triggered — Watch spending patterns shift',
  boom:              'Economic Boom — Consumer confidence surging',
  holiday_season:    'Holiday Season — Retail and travel spending spiking',
  competitor_launch: 'Competitor Launched — Churn risk rising for Platinum & Gold',
  bonus_season:      'Bonus Season — Luxury and travel spend surging',
  travel_surge:      'Travel Surge — Flights and hotels spiking',
}

export default function App() {
  const { transactions, metrics, metricsVersion, simStatus, worldEvent, activeEvents, connected } =
    useWebSocket()

  const [categoryFilter, setCategoryFilter] = useState(null)
  const [selectedAgent, setSelectedAgent]   = useState(null)

  const totalTx = simStatus.total_transactions || transactions.length
  const tick    = simStatus.tick || 0
  const date    = simStatus.simulated_date || '—'
  const state   = simStatus.state || 'idle'
  const speed   = simStatus.speed || 1

  const countedTx   = useCountUp(totalTx)
  const countedTick = useCountUp(tick)

  return (
    <div className="min-h-screen bg-white text-primary flex flex-col">

      {/* ── Navbar ── */}
      <header className="bg-white border-b border-border px-6 lg:px-16 h-16 flex items-center justify-between sticky top-0 z-30">
        <div className="flex items-center gap-4">
          <span className="font-black text-primary text-lg tracking-tight select-none">VAULTSIM</span>
          <div className="hidden sm:flex items-center gap-1.5 pl-3 border-l border-border">
            <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${
              connected ? 'bg-green-500 animate-pulse-dot' : 'bg-red-400'
            }`} />
            <span className="text-[10px] font-semibold uppercase tracking-[0.14em] text-text-muted">
              {connected ? 'Live' : 'Offline'}
            </span>
          </div>
        </div>

        {/* Center nav — decorative anchor links */}
        <nav className="hidden lg:flex items-center gap-8">
          {['Feed', 'Analytics', 'Scenarios', 'Risk'].map(item => (
            <span
              key={item}
              className="text-sm font-medium text-text-secondary hover:text-primary transition-colors duration-300 cursor-default relative group select-none"
            >
              {item}
              <span className="absolute -bottom-px left-0 w-0 h-px bg-primary group-hover:w-full transition-all duration-300 ease-out" />
            </span>
          ))}
        </nav>

        <SimulationControls simStatus={simStatus} />
      </header>

      {/* ── Stats Strip ── */}
      <div className="border-b border-border">
        <div className="grid grid-cols-2 lg:grid-cols-4 divide-x divide-border">
          {/* Stat 1 */}
          <div className="py-6 px-6 lg:px-8 animate-fade-up">
            <p className="text-[10px] font-semibold uppercase tracking-[0.15em] text-text-muted mb-2">
              Total Transactions
            </p>
            <div className="text-4xl lg:text-5xl font-black text-primary leading-none tabular-nums">
              {countedTx.toLocaleString()}
            </div>
          </div>

          {/* Stat 2 */}
          <div className="py-6 px-6 lg:px-8 animate-fade-up" style={{ animationDelay: '0.1s', opacity: 0, animationFillMode: 'forwards' }}>
            <p className="text-[10px] font-semibold uppercase tracking-[0.15em] text-text-muted mb-2">
              Simulation Tick
            </p>
            <div className="text-4xl lg:text-5xl font-black text-primary leading-none tabular-nums">
              {countedTick.toLocaleString()}
            </div>
          </div>

          {/* Stat 3 */}
          <div className="py-6 px-6 lg:px-8 animate-fade-up" style={{ animationDelay: '0.2s', opacity: 0, animationFillMode: 'forwards' }}>
            <p className="text-[10px] font-semibold uppercase tracking-[0.15em] text-text-muted mb-2">
              Simulated Date
            </p>
            <div className="text-2xl lg:text-3xl font-black text-primary leading-none">
              {date}
            </div>
          </div>

          {/* Stat 4 */}
          <div className="py-6 px-6 lg:px-8 animate-fade-up" style={{ animationDelay: '0.3s', opacity: 0, animationFillMode: 'forwards' }}>
            <p className="text-[10px] font-semibold uppercase tracking-[0.15em] text-text-muted mb-2">
              Status
            </p>
            <div className="flex items-center gap-2.5">
              <span className={`w-2.5 h-2.5 rounded-full shrink-0 ${
                state === 'running' ? 'bg-green-500 animate-pulse-dot' :
                state === 'paused'  ? 'bg-yellow-400' :
                'bg-border-strong'
              }`} />
              <span className="text-2xl lg:text-3xl font-black text-primary leading-none capitalize">
                {state}
              </span>
              {state === 'running' && (
                <span className="text-sm font-bold text-text-muted">{speed}×</span>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* ── World Event Banner ── */}
      {worldEvent && (
        <div className="animate-banner-in bg-primary text-white px-6 lg:px-16 py-3 flex items-center gap-3">
          <span className="text-[10px] font-bold uppercase tracking-[0.15em] opacity-50 shrink-0">
            {worldEvent.event?.replace(/_/g, ' ')}
          </span>
          <span className="w-px h-3 bg-white/25 shrink-0" />
          <span className="text-sm font-medium">
            {EVENT_BANNER[worldEvent.event] || worldEvent.message}
          </span>
        </div>
      )}

      {/* ── Main Content ── */}
      <main className="flex-1 grid grid-cols-1 lg:grid-cols-5 overflow-hidden">

        {/* Left column — 2/5 */}
        <aside className="lg:col-span-2 border-r border-border flex flex-col overflow-hidden">

          {/* Live Feed */}
          <section className="flex-1 px-5 pt-5 pb-3 overflow-hidden flex flex-col min-h-0">
            <div className="flex items-center justify-between mb-4 shrink-0">
              <div>
                <p className="text-[10px] font-semibold uppercase tracking-[0.15em] text-text-muted mb-1">
                  Real-time
                </p>
                <h2 className="text-sm font-bold text-primary">Transaction Feed</h2>
              </div>
              {categoryFilter && (
                <button
                  onClick={() => setCategoryFilter(null)}
                  className="text-[11px] font-semibold border border-primary text-primary px-2.5 py-1 rounded-full hover:bg-primary hover:text-white transition-all duration-200"
                >
                  {categoryFilter} ×
                </button>
              )}
            </div>
            <LiveFeed
              transactions={transactions}
              categoryFilter={categoryFilter}
              onAgentClick={setSelectedAgent}
            />
          </section>

          {/* Scenario Panel */}
          <section className="px-5 py-4 border-t border-border shrink-0">
            <div className="mb-3">
              <p className="text-[10px] font-semibold uppercase tracking-[0.15em] text-text-muted mb-1">
                Controls
              </p>
              <h2 className="text-sm font-bold text-primary">Scenario Events</h2>
            </div>
            <ScenarioPanel activeEvents={activeEvents} />
          </section>
        </aside>

        {/* Right column — 3/5 */}
        <div className="lg:col-span-3 flex flex-col overflow-auto">

          {/* Spend Heatmap */}
          <section className="px-6 pt-5 pb-4 border-b border-border">
            <div className="mb-4">
              <p className="text-[10px] font-semibold uppercase tracking-[0.15em] text-text-muted mb-1">
                Category Breakdown
              </p>
              <h2 className="text-sm font-bold text-primary">
                Spend Heatmap
                {categoryFilter && (
                  <span className="ml-2 font-normal text-text-muted">
                    — {categoryFilter}
                  </span>
                )}
              </h2>
            </div>
            <SpendHeatmap
              metricsVersion={metricsVersion}
              activeCategory={categoryFilter}
              onCategoryClick={cat => setCategoryFilter(cat === categoryFilter ? null : cat)}
            />
          </section>

          {/* Cohort Metrics */}
          <section className="px-6 pt-5 pb-4 border-b border-border">
            <div className="mb-4">
              <p className="text-[10px] font-semibold uppercase tracking-[0.15em] text-text-muted mb-1">
                Portfolio
              </p>
              <h2 className="text-sm font-bold text-primary">Cohort Spend by Card Tier</h2>
            </div>
            <CohortMetrics metricsVersion={metricsVersion} />
          </section>

          {/* Churn Risk */}
          <section className="px-6 pt-5 pb-5">
            <div className="mb-4">
              <p className="text-[10px] font-semibold uppercase tracking-[0.15em] text-text-muted mb-1">
                Risk Management
              </p>
              <h2 className="text-sm font-bold text-primary">Churn Risk Signals</h2>
            </div>
            <ChurnMini activeEvents={activeEvents} />
          </section>
        </div>
      </main>

      {/* Agent Detail Panel */}
      {selectedAgent && (
        <AgentCard tx={selectedAgent} onClose={() => setSelectedAgent(null)} />
      )}
    </div>
  )
}

function ChurnMini({ activeEvents }) {
  const [churn, setChurn] = useState(null)

  const fetchChurn = () =>
    fetch('http://localhost:8000/metrics/churn_risk')
      .then(r => r.json())
      .then(setChurn)
      .catch(() => {})

  useEffect(() => { fetchChurn() }, [])

  const hasCompetitor = activeEvents.includes('competitor_launch')

  const buckets = [
    { label: 'High Risk',   value: churn?.high_risk?.length   ?? null, dot: '#EF4444', alert: hasCompetitor },
    { label: 'Medium Risk', value: churn?.medium_risk?.length ?? null, dot: '#F59E0B', alert: false },
    { label: 'Low Risk',    value: churn?.low_risk_count      ?? null, dot: '#10B981', alert: false },
  ]

  return (
    <div className="flex items-start gap-3">
      <div className="flex-1 grid grid-cols-3 gap-3 stagger-children">
        {buckets.map(({ label, value, dot, alert }) => (
          <div
            key={label}
            className={`rounded-xl p-4 border transition-colors duration-300 ${
              alert ? 'border-red-200 bg-red-50' : 'border-border bg-surface-1'
            }`}
          >
            <div className="flex items-center gap-1.5 mb-3">
              <span className="w-1.5 h-1.5 rounded-full shrink-0" style={{ backgroundColor: dot }} />
              <span className="text-[10px] font-semibold uppercase tracking-[0.12em] text-text-muted">
                {label}
              </span>
            </div>
            <div className="text-2xl font-black text-primary tabular-nums leading-none">
              {value !== null ? value.toLocaleString() : '—'}
            </div>
            <div className="text-[11px] text-text-muted mt-1">agents</div>
          </div>
        ))}
      </div>
      <button
        onClick={fetchChurn}
        className="shrink-0 px-3 py-2 text-[11px] font-semibold border border-border text-text-secondary rounded-lg hover:border-primary hover:text-primary transition-all duration-200"
      >
        Refresh
      </button>
    </div>
  )
}
