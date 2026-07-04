const LABEL_STYLES = {
  CRITICAL: 'bg-red-500/20 text-red-300 ring-red-500/40',
  HIGH: 'bg-orange-500/20 text-orange-300 ring-orange-500/40',
  MEDIUM: 'bg-yellow-500/20 text-yellow-300 ring-yellow-500/40',
  LOW: 'bg-green-500/20 text-green-300 ring-green-500/40',
}

function Gauge({ score }) {
  const r = 52
  const c = 2 * Math.PI * r
  const pct = Math.max(0, Math.min(100, score))
  const offset = c - (pct / 100) * c
  const color = pct >= 70 ? '#22c55e' : pct >= 45 ? '#facc15' : pct >= 25 ? '#f97316' : '#dc2626'
  return (
    <svg viewBox="0 0 140 140" className="w-40 h-40">
      <circle cx="70" cy="70" r={r} fill="none" stroke="#1f2a44" strokeWidth="12" />
      <circle
        cx="70"
        cy="70"
        r={r}
        fill="none"
        stroke={color}
        strokeWidth="12"
        strokeLinecap="round"
        strokeDasharray={c}
        strokeDashoffset={offset}
        transform="rotate(-90 70 70)"
        style={{ transition: 'stroke-dashoffset 0.8s ease' }}
      />
      <text x="70" y="66" textAnchor="middle" className="fill-slate-100" style={{ fontSize: 28, fontWeight: 700 }}>
        {pct.toFixed(0)}
      </text>
      <text x="70" y="88" textAnchor="middle" className="fill-slate-400" style={{ fontSize: 11 }}>
        causal validity
      </text>
    </svg>
  )
}

export default function AuditSummary({ audit }) {
  const label = audit.overall_risk_label
  const spuriousCount = audit.feature_scores.filter(
    (f) => f.risk_label !== 'LOW',
  ).length
  const total = audit.feature_scores.length

  return (
    <div className="rounded-xl border border-axiom-border bg-axiom-panel p-6 flex flex-col md:flex-row items-center gap-6">
      <Gauge score={audit.overall_causal_validity_score} />
      <div className="flex-1">
        <div className="flex items-center gap-3 mb-2">
          <h2 className="text-xl font-bold">Overall Causal Validity</h2>
          <span className={`text-xs px-2 py-0.5 rounded-full ring-1 ${LABEL_STYLES[label]}`}>
            {label} RISK
          </span>
        </div>
        <p className="text-sm text-slate-300 leading-relaxed">
          Your model's decisions are{' '}
          <span className="font-semibold text-slate-100">
            {audit.overall_causal_validity_score.toFixed(0)}%
          </span>{' '}
          causally grounded.{' '}
          <span className="font-semibold text-orange-300">{spuriousCount}</span> of{' '}
          {total} features are spuriously relied upon.
        </p>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-4 text-xs">
          <Stat label="Environments" value={audit.environments_used} />
          <Stat
            label="Env column"
            value={audit.synthetic_environments ? 'synthetic' : audit.environments_column || '—'}
          />
          <Stat label="Invariant" value={audit.icp_summary.invariant_features.length} />
          <Stat
            label="Baseline acc."
            value={audit.baseline_accuracy != null ? `${(audit.baseline_accuracy * 100).toFixed(0)}%` : '—'}
          />
        </div>
      </div>
    </div>
  )
}

function Stat({ label, value }) {
  return (
    <div className="rounded-lg bg-axiom-bg/60 border border-axiom-border px-3 py-2">
      <div className="text-slate-500">{label}</div>
      <div className="font-mono text-slate-200 text-sm">{value}</div>
    </div>
  )
}
