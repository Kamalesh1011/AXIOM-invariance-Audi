import AuditSummary from '../components/AuditSummary.jsx'
import SpuriousScoreCard from '../components/SpuriousScoreCard.jsx'
import DAGGraph from '../components/DAGGraph.jsx'

export default function AuditResults({ audit, dag, onContinue, onBack }) {
  if (!audit) {
    return <div className="text-slate-400">No audit result available. Run an audit first.</div>
  }

  const auditScores = {}
  audit.feature_scores.forEach((f) => {
    auditScores[f.feature] = { risk_label: f.risk_label, spurious_risk_score: f.spurious_risk_score }
  })

  const dagNodes = audit.dag?.nodes || dag.nodes
  const dagEdges = audit.dag?.edges || dag.edges

  return (
    <div className="space-y-6">
      <div>
        <div className="text-xs font-semibold text-axiom-accent uppercase tracking-wider">Step 3</div>
        <h2 className="text-2xl font-bold mt-1">Audit results</h2>
        <p className="text-sm text-slate-400 mt-1">
          Audit ID: <span className="font-mono text-slate-300">{audit.audit_id}</span>
        </p>
      </div>

      <AuditSummary audit={audit} />

      <div>
        <h3 className="font-semibold mb-3">Feature risk scores</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {audit.feature_scores.map((s) => (
            <SpuriousScoreCard key={s.feature} score={s} />
          ))}
        </div>
      </div>

      {dagNodes.length > 0 && (
        <div>
          <h3 className="font-semibold mb-3">Causal DAG — colored by spurious risk</h3>
          <div className="rounded-xl border border-axiom-border bg-axiom-panel p-3 h-[420px]">
            <DAGGraph
              nodes={dagNodes}
              edges={dagEdges}
              auditScores={auditScores}
            />
          </div>
          <Legend />
        </div>
      )}

      <div className="flex justify-between">
        <button onClick={onBack} className="text-sm text-slate-400 hover:text-slate-200">
          ← Back to DAG Editor
        </button>
        <button
          onClick={onContinue}
          className="px-5 py-2.5 rounded-lg bg-axiom-accent text-white font-medium hover:bg-indigo-500 transition"
        >
          Run Distribution Shift Simulation →
        </button>
      </div>
    </div>
  )
}

function Legend() {
  const items = [
    ['CRITICAL', '#dc2626'],
    ['HIGH', '#f97316'],
    ['MEDIUM', '#facc15'],
    ['LOW', '#4ade80'],
  ]
  return (
    <div className="flex gap-4 mt-2 text-xs text-slate-400">
      {items.map(([label, color]) => (
        <div key={label} className="flex items-center gap-1.5">
          <span className="h-3 w-3 rounded-full" style={{ background: color }} />
          {label}
        </div>
      ))}
    </div>
  )
}
