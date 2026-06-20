const API = 'http://localhost:8000'
const SPEEDS = [1, 2, 5, 10]

export default function SimulationControls({ simStatus }) {
  const { state, speed = 1 } = simStatus

  async function post(path, body) {
    try {
      await fetch(API + path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: body ? JSON.stringify(body) : undefined,
      })
    } catch (e) {
      console.error(e)
    }
  }

  return (
    <div className="flex items-center gap-2.5 flex-wrap">
      {/* Start / Pause / Resume */}
      {state === 'idle' && (
        <button
          onClick={() => post('/simulation/start')}
          className="px-4 py-2 rounded-full text-xs font-bold bg-primary text-white hover:bg-[#2A2A2A] transition-colors duration-200"
        >
          Start
        </button>
      )}
      {state === 'running' && (
        <button
          onClick={() => post('/simulation/pause')}
          className="px-4 py-2 rounded-full text-xs font-bold border border-primary text-primary hover:bg-primary hover:text-white transition-all duration-200"
        >
          Pause
        </button>
      )}
      {state === 'paused' && (
        <button
          onClick={() => post('/simulation/resume')}
          className="px-4 py-2 rounded-full text-xs font-bold bg-primary text-white hover:bg-[#2A2A2A] transition-colors duration-200"
        >
          Resume
        </button>
      )}

      {/* Speed selector */}
      <div className="flex items-center border border-border rounded-full p-0.5">
        {SPEEDS.map(s => (
          <button
            key={s}
            onClick={() => post('/simulation/speed', { multiplier: s })}
            className={`px-2.5 py-1 rounded-full text-[11px] font-bold transition-all duration-200 ${
              speed === s
                ? 'bg-primary text-white'
                : 'text-text-muted hover:text-primary'
            }`}
          >
            {s}×
          </button>
        ))}
      </div>
    </div>
  )
}
