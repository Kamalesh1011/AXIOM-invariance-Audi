import { useMemo, useState } from 'react'
import ShiftChart from '../components/ShiftChart.jsx'
import { runShift, exportAuditUrl } from '../api/client.js'

export default function ShiftSimulator({ audit, auditId, sessionId, targetColumn, onBack }) {
  const highRisk = useMemo(
    () =>
      (audit?.feature_scores || []).filter((f) => f.risk_label === 'HIGH' || f.risk_label === 'CRITICAL'),
    [audit],
  )
  const allFeatures = useMemo(() => (audit?.feature_scores || []).map((f) => f.feature), [audit])

  const [selected, setSelected] = useState(() => new Set(highRisk.map((f) => f.feature)))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)

  const toggle = (feat) => {
    setSelected((prev) => {
      const next = new Set(prev)
      if (next.has(feat)) next.delete(feat)
      else next.add(feat)
      return next
    })
  }

  const handleRun = async () => {
    setBusy(true)
    setError(null)
    setResult(null)
    try {
      const { data } = await runShift({
        session_id: sessionId,
        audit_id: auditId,
        spurious_features: Array.from(selected),
        target_column: targetColumn,
      })
      setResult(data)
    } catch (e) {
      setError(e.response?.data?.detail || e.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <div className="text-xs font-semibold text-axiom-accent uppercase tracking-wider">Step 4</div>
        <h2 className="text-2xl font-bold mt-1">Distribution shift simulation</h2>
        <p className="text-sm text-slate-400 mt-1 max-w-2xl">
          Corrupt the spurious features at increasing intensities and measure how the model's
          accuracy degrades — the real-world risk when the deployment context differs from training.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-300">
          {error}
        </div>
      )}

      <div className="rounded-xl border border-axiom-border bg-axiom-panel p-5">
        <h3 className="font-semibold mb-3">Spurious features to shift</h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2">
          {allFeatures.map((f) => {
            const score = audit.feature_scores.find((s) => s.feature === f)
            const isHigh = score && (score.risk_label === 'HIGH' || score.risk_label === 'CRITICAL')
            return (
              <label
                key={f}
                className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-sm cursor-pointer ${
                  selected.has(f) ? 'border-axiom-accent bg-axiom-accent/10' : 'border-axiom-border bg-axiom-bg/40'
                }`}
              >
                <input
                  type="checkbox"
                  checked={selected.has(f)}
                  onChange={() => toggle(f)}
                  className="accent-axiom-accent"
                />
                <span className="flex-1 truncate">{f}</span>
                {isHigh && (
                  <span className="text-[10px] px-1.5 py-0.5 rounded bg-orange-500/20 text-orange-300">
                    {score.risk_label}
                  </span>
                )}
              </label>
            )
          })}
        </div>
        <div className="mt-4 flex items-center gap-3">
          <button
            onClick={handleRun}
            disabled={busy || selected.size === 0}
            className="px-5 py-2.5 rounded-lg bg-axiom-accent text-white font-medium disabled:opacity-50"
          >
            {busy ? 'Simulating…' : 'Run Simulation'}
          </button>
          <span className="text-xs text-slate-500">{selected.size} feature(s) selected</span>
        </div>
      </div>

      {result && (
        <div className="grid grid-cols-1 lg:grid-cols-[1fr_320px] gap-6">
          <div className="rounded-xl border border-axiom-border bg-axiom-panel p-4">
            <h3 className="font-semibold mb-2">Accuracy degradation curve</h3>
            <ShiftChart
              curve={result.degradation_curve}
              baseline={result.baseline_accuracy}
              worstCase={result.worst_case}
            />
          </div>

          <div className="space-y-4">
            <div className="rounded-xl border border-orange-500/40 bg-orange-500/10 p-5">
              <h3 className="font-semibold text-orange-300 mb-2">Worst-case scenario</h3>
              <p className="text-lg text-slate-100 leading-snug">{result.worst_case.summary_text}</p>
              <p className="text-xs text-slate-400 mt-2">
                This is the real-world risk when deployment context differs from training.
              </p>
            </div>

            <div className="rounded-xl border border-axiom-border bg-axiom-panel p-4 text-sm">
              <div className="flex justify-between py-1">
                <span className="text-slate-400">Baseline accuracy</span>
                <span className="font-mono text-slate-200">
                  {(result.baseline_accuracy * 100).toFixed(1)}%
                </span>
              </div>
              <div className="flex justify-between py-1">
                <span className="text-slate-400">Worst-case accuracy</span>
                <span className="font-mono text-slate-200">
                  {(result.worst_case.accuracy * 100).toFixed(1)}%
                </span>
              </div>
              <div className="flex justify-between py-1">
                <span className="text-slate-400">At shift intensity</span>
                <span className="font-mono text-slate-200">
                  {(result.worst_case.shift_intensity * 100).toFixed(0)}%
                </span>
              </div>
            </div>

            <a
              href={exportAuditUrl(auditId)}
              className="block text-center px-4 py-2.5 rounded-lg border border-axiom-border bg-axiom-panel text-sm hover:bg-axiom-bg transition"
            >
              ↓ Export audit report (JSON)
            </a>
          </div>
        </div>
      )}

      <div className="flex justify-start">
        <button onClick={onBack} className="text-sm text-slate-400 hover:text-slate-200">
          ← Back to Audit Results
        </button>
      </div>
    </div>
  )
}
