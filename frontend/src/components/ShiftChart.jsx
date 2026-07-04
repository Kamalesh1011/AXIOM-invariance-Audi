import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ReferenceDot, ResponsiveContainer, Legend } from 'recharts'

export default function ShiftChart({ curve, baseline, worstCase }) {
  const data = curve.map((p) => ({
    intensity: p.shift_intensity * 100,
    accuracy: p.accuracy * 100,
    baseline: baseline * 100,
  }))
  const worst = worstCase
    ? {
        x: worstCase.shift_intensity * 100,
        y: worstCase.accuracy * 100,
      }
    : null

  return (
    <div className="w-full h-80">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 10, right: 20, bottom: 30, left: 10 }}>
          <CartesianGrid stroke="#1f2a44" strokeDasharray="3 3" />
          <XAxis
            dataKey="intensity"
            type="number"
            domain={[0, 100]}
            tickFormatter={(v) => `${v}%`}
            stroke="#64748b"
            label={{ value: 'Distribution Shift Intensity', position: 'insideBottom', offset: -15, fill: '#94a3b8' }}
          />
          <YAxis
            domain={[0, 100]}
            tickFormatter={(v) => `${v}%`}
            stroke="#64748b"
            label={{ value: 'Model Accuracy', angle: -90, position: 'insideLeft', fill: '#94a3b8' }}
          />
          <Tooltip
            contentStyle={{ background: '#121a2f', border: '1px solid #1f2a44', borderRadius: 8 }}
            formatter={(v) => `${v.toFixed(1)}%`}
            labelFormatter={(l) => `Shift: ${l}%`}
          />
          <Legend />
          <Line
            type="monotone"
            dataKey="baseline"
            name="Baseline (no shift)"
            stroke="#22c55e"
            strokeWidth={2}
            strokeDasharray="6 4"
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="accuracy"
            name="Under spurious shift"
            stroke="#dc2626"
            strokeWidth={2.5}
            dot={{ r: 3 }}
          />
          {worst && (
            <ReferenceDot
              x={worst.x}
              y={worst.y}
              r={7}
              fill="#f97316"
              stroke="#fff"
              strokeWidth={1.5}
              label={{ value: 'worst case', position: 'top', fill: '#f97316', fontSize: 11 }}
            />
          )}
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
