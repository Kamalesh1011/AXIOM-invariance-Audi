import { useCallback, useEffect, useState } from 'react'
import Upload from './pages/Upload.jsx'
import DAGEditor from './pages/DAGEditor.jsx'
import AuditResults from './pages/AuditResults.jsx'
import ShiftSimulator from './pages/ShiftSimulator.jsx'

const STEPS = ['Upload', 'DAG Editor', 'Audit Results', 'Shift Simulator']

export default function App() {
  const [step, setStep] = useState(0)
  const [sessionId, setSessionId] = useState(null)
  const [modelMeta, setModelMeta] = useState(null) // { features, model_type }
  const [datasetMeta, setDatasetMeta] = useState(null) // { columns, shape }
  const [config, setConfig] = useState({ targetColumn: null, environmentsColumn: null })
  const [dag, setDag] = useState({ nodes: [], edges: [] })
  const [audit, setAudit] = useState(null) // full AuditResult
  const [auditId, setAuditId] = useState(null)

  const goTo = useCallback((i) => setStep(Math.max(0, Math.min(STEPS.length - 1, i))), [])

  // Restore a saved DAG when entering the editor step if we already have an audit.
  useEffect(() => {
    if (step === 2 && audit?.dag) {
      setDag({ nodes: audit.dag.nodes, edges: audit.dag.edges })
    }
  }, [step, audit])

  return (
    <div className="min-h-screen flex flex-col">
      <Header />
      <Stepper steps={STEPS} current={step} onJump={goTo} />
      <main className="flex-1 w-full max-w-7xl mx-auto px-6 py-8">
        {step === 0 && (
          <Upload
            sessionId={sessionId}
            setSessionId={setSessionId}
            modelMeta={modelMeta}
            setModelMeta={setModelMeta}
            datasetMeta={datasetMeta}
            setDatasetMeta={setDatasetMeta}
            config={config}
            setConfig={setConfig}
            onContinue={() => goTo(1)}
          />
        )}
        {step === 1 && (
          <DAGEditor
            sessionId={sessionId}
            targetColumn={config.targetColumn}
            dag={dag}
            setDag={setDag}
            datasetMeta={datasetMeta}
            config={config}
            setConfig={setConfig}
            onAuditComplete={(res) => {
              setAudit(res)
              setAuditId(res.audit_id)
              goTo(2)
            }}
            onBack={() => goTo(0)}
          />
        )}
        {step === 2 && (
          <AuditResults
            audit={audit}
            sessionId={sessionId}
            dag={dag}
            onContinue={() => goTo(3)}
            onBack={() => goTo(1)}
          />
        )}
        {step === 3 && (
          <ShiftSimulator
            audit={audit}
            auditId={auditId}
            sessionId={sessionId}
            targetColumn={config.targetColumn}
            onBack={() => goTo(2)}
          />
        )}
      </main>
      <footer className="border-t border-axiom-border py-4 text-center text-xs text-slate-500">
        AXIOM — Causal Invariance Auditor · No LLMs · Pure causal ML
      </footer>
    </div>
  )
}

function Header() {
  return (
    <header className="border-b border-axiom-border bg-axiom-panel/60 backdrop-blur">
      <div className="max-w-7xl mx-auto px-6 py-4 flex items-center gap-3">
        <div className="h-8 w-8 rounded-lg bg-gradient-to-br from-axiom-accent to-indigo-400 flex items-center justify-center font-bold">
          A
        </div>
        <div>
          <h1 className="text-lg font-bold tracking-tight">AXIOM</h1>
          <p className="text-xs text-slate-400 -mt-0.5">Causal Invariance Auditor</p>
        </div>
      </div>
    </header>
  )
}

function Stepper({ steps, current, onJump }) {
  return (
    <nav className="border-b border-axiom-border bg-axiom-bg">
      <ol className="max-w-7xl mx-auto px-6 py-3 flex items-center gap-2 overflow-x-auto">
        {steps.map((label, i) => {
          const active = i === current
          const done = i < current
          return (
            <li key={label} className="flex items-center gap-2">
              <button
                onClick={() => onJump(i)}
                className={`flex items-center gap-2 rounded-full px-3 py-1.5 text-sm transition ${
                  active
                    ? 'bg-axiom-accent text-white'
                    : done
                    ? 'text-slate-300 hover:bg-axiom-panel'
                    : 'text-slate-500 hover:bg-axiom-panel'
                }`}
              >
                <span
                  className={`h-5 w-5 rounded-full flex items-center justify-center text-xs font-bold ${
                    active ? 'bg-white/20' : done ? 'bg-axiom-ok/20 text-axiom-ok' : 'bg-axiom-panel'
                  }`}
                >
                  {done ? '✓' : i + 1}
                </span>
                {label}
              </button>
              {i < steps.length - 1 && <span className="text-slate-600">→</span>}
            </li>
          )
        })}
      </ol>
    </nav>
  )
}
