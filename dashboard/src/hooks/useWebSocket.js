import { useEffect, useRef, useState } from 'react'

const WS_URL = 'ws://localhost:8000/ws'
const MAX_FEED = 20

export function useWebSocket() {
  const [transactions, setTransactions]   = useState([])
  const [metrics, setMetrics]             = useState({ cohort_spend: {}, category_totals: {}, active_agents: 0 })
  const [metricsVersion, setMetricsVersion] = useState(0)
  const [simStatus, setSimStatus]         = useState({ state: 'idle', tick: 0, simulated_date: '—', speed: 1, total_transactions: 0 })
  const [worldEvent, setWorldEvent]       = useState(null)   // cleared after 8s
  const [activeEvents, setActiveEvents]   = useState([])
  const [connected, setConnected]         = useState(false)
  const wsRef      = useRef(null)
  const timerRef   = useRef(null)
  const pausedRef  = useRef(false)   // tracks paused state inside the WS closure

  useEffect(() => {
    let cancelled = false

    function connect() {
      if (cancelled) return
      const ws = new WebSocket(WS_URL)
      wsRef.current = ws

      ws.onopen  = () => { if (!cancelled) setConnected(true) }
      ws.onclose = () => {
        if (!cancelled) {
          setConnected(false)
          setTimeout(connect, 2500)
        }
      }
      ws.onerror = () => ws.close()

      ws.onmessage = (e) => {
        const msg = JSON.parse(e.data)
        if (msg.type === 'transaction') {
          // Drop incoming transactions while paused so the feed freezes immediately.
          if (!pausedRef.current) {
            setTransactions(prev => [{ ...msg.data, _receivedAt: Date.now() }, ...prev].slice(0, MAX_FEED))
          }
        } else if (msg.type === 'metrics_update') {
          setMetrics(msg.data)
          setMetricsVersion(v => v + 1)
        } else if (msg.type === 'status') {
          pausedRef.current = msg.data.paused ?? false
          setSimStatus(msg.data)
        } else if (msg.type === 'world_event') {
          setWorldEvent(msg.data)
          setActiveEvents(prev => prev.includes(msg.data.event) ? prev : [...prev, msg.data.event])
          clearTimeout(timerRef.current)
          timerRef.current = setTimeout(() => setWorldEvent(null), 8000)
        }
      }
    }

    connect()
    return () => {
      cancelled = true
      clearTimeout(timerRef.current)
      wsRef.current?.close()
    }
  }, [])

  return { transactions, metrics, metricsVersion, simStatus, worldEvent, activeEvents, connected }
}
