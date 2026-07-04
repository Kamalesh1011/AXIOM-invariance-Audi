const RISK_STYLES = {
  CRITICAL: { bg: 'bg-red-500/15', text: 'text-red-400', ring: 'ring-red-500/40', bar: 'bg-red-500' },
  HIGH: { bg: 'bg-orange-500/15', text: 'text-orange-400', ring: 'ring-orange-500/40', bar: 'bg-orange-500' },
  MEDIUM: { bg: 'bg-yellow-500/15', text: 'text-yellow-400', ring: 'ring-yellow-500/40', bar: 'bg-yellow-500' },
  LOW: { bg: 'bg-green-500/15', text: 'text-green-400', ring: 'ring-green-500/40', bar: 'bg-green-500' },
}

function Bar({ label, value, color, sub }) {
  return (
    <div>
      <div className="flex justify-between text-xs text-slate-400 mb-1">
        <span>{label}</span>
        <span className="font-mono text-slate-300">{value.toFixed(0)}%</span>
      </div>
      <div className="h-2 rounded-full bg-axiom-border overflow-hidden">
        <div className={`h-full ${color}`} style={{ width: `${Math.min(100, Math.max(0, value))}%` }} />
      </div>
      {sub && <div className="text-[10px] text-slate-500 mt-0.5">{sub}</div>}
    </div>
  )
}

export default function SpuriousScoreCard({ score }) {
  const s = RISK_STYLES[score.risk_label] || RISK_STYLES.LOW
  return (
    <div className={`rounded-xl border border-axiom-border ${s.bg} p-4 ring-1 ${s.ring}`}>
      <div className="flex items-start justify-between gap-3 mb-3">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="font-semibold text-slate-100">{score.feature}</h3>
            {score.is_causal_parent && (
              <span className="text-[10px] px-1.5 py-0.5 rounded bg-green-500/20 text-green-300">
                causal parent
              </span>
            )}
          </div>
          <div className="text-xs text-slate-500 mt-0.5">
            ICP p={score.icp_p_value?.toFixed(3) ?? 'n/a'} · {score.risk_label === 'LOW' ? 'invariant' : 'non-invariant'}
          </div>
        </div>
        <div className="text-right">
          <div className={`text-2xl font-bold ${s.text}`}>{score.spurious_risk_score.toFixed(2)}</div>
          <div className={`text-[10px] font-semibold ${s.text}`}>{score.risk_label} RISK</div>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 mb-3">
        <Bar label="Model Reliance" value={score.model_reliance_pct} color="bg-red-500/80" />
        <Bar label="Causal Validity" value={score.causal_validity_score * 100} color="bg-green-500/80" />
      </div>

      <p className="text-xs italic text-slate-400 leading-relaxed">{score.explanation}</p>
    </div>
  )
}
