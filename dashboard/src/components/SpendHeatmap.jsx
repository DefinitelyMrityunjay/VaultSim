import { useState, useEffect, useCallback } from 'react'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell,
} from 'recharts'

const API = 'http://localhost:8000'
const POLL_MS = 5000

// Muted palette — preserves readability while fitting the monochrome brand
const CATEGORY_COLORS = {
  retail:        '#0A0A0A',
  flights:       '#374151',
  hotels:        '#6366F1',
  dining:        '#D97706',
  groceries:     '#059669',
  entertainment: '#4B5563',
  fuel:          '#DC2626',
  transit:       '#9CA3AF',
}

function fmt(v) {
  if (v >= 10_000_000) return `₹${(v / 10_000_000).toFixed(1)}Cr`
  if (v >= 100_000)    return `₹${(v / 100_000).toFixed(1)}L`
  if (v >= 1_000)      return `₹${(v / 1_000).toFixed(1)}K`
  return `₹${v}`
}

const CustomTooltip = ({ active, payload }) => {
  if (!active || !payload?.length) return null
  const { name, value } = payload[0].payload
  return (
    <div className="bg-white border border-border rounded-xl px-3 py-2.5 text-sm">
      <div className="font-semibold text-primary capitalize mb-0.5">{name}</div>
      <div className="font-bold text-text-secondary">{fmt(value)}</div>
    </div>
  )
}

export default function SpendHeatmap({ metricsVersion, activeCategory, onCategoryClick }) {
  const [data, setData] = useState([])

  const fetchData = useCallback(() => {
    fetch(`${API}/metrics/categories`)
      .then(r => r.json())
      .then(rows => {
        setData(
          rows
            .map(r => ({ name: r.category, value: Number(r.total_spend) }))
            .sort((a, b) => b.value - a.value)
        )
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

  if (data.length === 0) {
    return (
      <div className="flex items-center justify-center h-40 text-text-muted text-sm">
        Waiting for spend data…
      </div>
    )
  }

  // data is sorted descending so index 0 holds the maximum.
  const maxValue = data[0].value

  return (
    <div>
      <ResponsiveContainer width="100%" height={200}>
        <BarChart data={data} layout="vertical" margin={{ top: 0, right: 16, left: 72, bottom: 0 }}>
          <XAxis
            type="number"
            domain={[0, maxValue]}
            tickFormatter={fmt}
            tick={{ fill: '#A0A0A0', fontSize: 11, fontFamily: 'Inter, sans-serif' }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            type="category"
            dataKey="name"
            tick={({ x, y, payload }) => (
              <text x={x} y={y} dy={4} textAnchor="end" fill="#6B6B6B" fontSize={12} fontFamily="Inter, sans-serif" fontWeight={500}>
                {payload.value}
              </text>
            )}
            axisLine={false}
            tickLine={false}
            width={68}
          />
          <Tooltip content={<CustomTooltip />} cursor={{ fill: '#F7F7F7' }} />
          <Bar dataKey="value" radius={[0, 4, 4, 0]} maxBarSize={24} onClick={({ name }) => onCategoryClick(name)}>
            {data.map(entry => (
              <Cell
                key={entry.name}
                fill={CATEGORY_COLORS[entry.name] || '#0A0A0A'}
                opacity={!activeCategory || activeCategory === entry.name ? 1 : 0.15}
                cursor="pointer"
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>

      {activeCategory && (
        <div className="mt-2 text-center">
          <button
            onClick={() => onCategoryClick(null)}
            className="text-xs font-medium text-text-secondary hover:text-primary border border-border rounded-full px-3 py-1 hover:border-primary transition-all duration-200"
          >
            Clear filter — {activeCategory}
          </button>
        </div>
      )}
    </div>
  )
}
