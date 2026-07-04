import { useState } from 'react'
import DAGGraph from '../components/DAGGraph.jsx'
import { inferDag, saveDag, runAudit } from '../api/client.js'

export default function DAGEditor({
  sessionId,
  targetColumn,
  dag,
  setDag,
  datasetMeta,
  config,
  setConfig,
  onAuditComplete,
  onBack,
}) {
  const [mode, setMode] = useState('infer') // 'infer' | 'manual'
  const [busy, setBusy] = useState(null) // 'infer' | 'validate' | 'audit'
  const [error, setError] = useState(null)
  const [msg, setMsg] = useState(null)
  const [newNode, setNewNode] = useState('')
  const [edgeFrom, setEdgeFrom] = useState('')
  const [edgeTo, setEdgeTo] = useState('')

  const columns = datasetMeta?.columns?.map((c) => c.name) || []
  const nodeIds = dag.nodes.map((n) => n.id)

  const handleInfer = async () => {
    setBusy('infer')
    setError(null)
    setMsg(null)
    try {
      const { data } = await inferDag({
        session_id: sessionId,
        target_column: targetColumn,
        significance_level: 0.05,
        environments_column: config.environmentsColumn || null,
      })
      setDag({ nodes: data.nodes, edges: data.edges })
      setMsg(`Inferred DAG via ${data.method}: ${data.nodes.length} nodes, ${data.edges.length} edges.`)
    } catch (e) {
      setError(e.response?.data?.detail || e.message)
    } finally {
      setBusy(null)
    }
  }

  const addNode = () => {
    const id = newNode.trim()
    if (!id) return
    if (nodeIds.includes(id)) return
    setDag({
      nodes: [...dag.nodes, { id, label: id }],
      edges: dag.edges,
    })
    setNewNode('')
  }

  const addEdge = () => {
    if (!edgeFrom || !edgeTo || edgeFrom === edgeTo) return
    const exists = dag.edges.some((e) => e.source === edgeFrom && e.target === edgeTo)
    if (exists) return
    const next = { nodes: dag.nodes, edges: [...dag.edges, { source: edgeFrom, target: edgeTo }] }
    setDag(next)
    setEdgeFrom('')
    setEdgeTo('')
  }

  const deleteNode = (id) => {
    setDag({
      nodes: dag.nodes.filter((n) => n.id !== id),
      edges: dag.edges.filter((e) => e.source !== id && e.target !== id),
    })
  }

  const handleValidate = async () => {
    setBusy('validate')
    setError(null)
    setMsg(null)
    try {
      await saveDag({ session_id: sessionId, nodes: dag.nodes, edges: dag.edges })
      setMsg('DAG is acyclic and saved.')
    } catch (e) {
      setError(e.response?.data?.detail || e.message)
    } finally {
      setBusy(null)
    }
  }

  const handleRunAudit = async () => {
    setBusy('audit')
    setError(null)
    setMsg(null)
    try {
      // Persist the DAG first.
      await saveDag({ session_id: sessionId, nodes: dag.nodes, edges: dag.edges })
      const { data } = await runAudit({
        session_id: sessionId,
        target_column: targetColumn,
        environments_column: config.environmentsColumn || null,
        dag_edges: dag.edges,
      })
      onAuditComplete(data)
    } catch (e) {
      setError(e.response?.data?.detail || e.message)
    } finally {
      setBusy(null)
    }
  }

  const parentIds = dag.edges.filter((e) => e.target === targetColumn).map((e) => e.source)

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <div className="text-xs font-semibold text-axiom-accent uppercase tracking-wider">Step 2</div>
          <h2 className="text-2xl font-bold mt-1">Build / edit the causal DAG</h2>
          <p className="text-sm text-slate-400 mt-1">
            Target: <span className="text-slate-200 font-mono">{targetColumn}</span>
          </p>
        </div>
        <div className="flex rounded-lg border border-axiom-border overflow-hidden">
          <button
            onClick={() => setMode('infer')}
            className={`px-3 py-1.5 text-sm ${mode === 'infer' ? 'bg-axiom-accent text-white' : 'bg-axiom-panel text-slate-300'}`}
          >
            Infer automatically
          </button>
          <button
            onClick={() => setMode('manual')}
            className={`px-3 py-1.5 text-sm ${mode === 'manual' ? 'bg-axiom-accent text-white' : 'bg-axiom-panel text-slate-300'}`}
          >
            Draw manually
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-300">
          {error}
        </div>
      )}
      {msg && (
        <div className="rounded-lg border border-green-500/40 bg-green-500/10 px-4 py-3 text-sm text-green-300">
          {msg}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-[1fr_280px] gap-6">
        <div className="rounded-xl border border-axiom-border bg-axiom-panel p-3 h-[480px]">
          {dag.nodes.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-slate-500 text-sm gap-3">
              <p>No DAG yet. {mode === 'infer' ? 'Run inference to populate.' : 'Add nodes on the right.'}</p>
              {mode === 'infer' && (
                <button
                  onClick={handleInfer}
                  disabled={busy === 'infer'}
                  className="px-4 py-2 rounded-lg bg-axiom-accent text-white text-sm disabled:opacity-50"
                >
                  {busy === 'infer' ? 'Inferring…' : 'Infer DAG from dataset'}
                </button>
              )}
            </div>
          ) : (
            <DAGGraph
              nodes={dag.nodes}
              edges={dag.edges}
              targetId={targetColumn}
              parentIds={parentIds}
              editable={mode === 'manual'}
              onDeleteNode={deleteNode}
            />
          )}
        </div>

        <div className="space-y-4">
          <div className="rounded-xl border border-axiom-border bg-axiom-panel p-4 space-y-3">
            <h3 className="font-semibold text-sm">Controls</h3>

            {mode === 'infer' && (
              <button
                onClick={handleInfer}
                disabled={busy === 'infer'}
                className="w-full px-3 py-2 rounded-lg bg-axiom-accent text-white text-sm disabled:opacity-50"
              >
                {busy === 'infer' ? 'Inferring…' : 'Re-run PC inference'}
              </button>
            )}

            {mode === 'manual' && (
              <>
                <div>
                  <label className="text-xs text-slate-400">Add node</label>
                  <div className="flex gap-2 mt-1">
                    <input
                      value={newNode}
                      onChange={(e) => setNewNode(e.target.value)}
                      placeholder="feature name"
                      className="flex-1 rounded bg-axiom-bg border border-axiom-border px-2 py-1.5 text-sm"
                    />
                    <button onClick={addNode} className="px-3 py-1.5 rounded bg-axiom-border text-sm">
                      Add
                    </button>
                  </div>
                </div>
                <div>
                  <label className="text-xs text-slate-400">Add edge</label>
                  <div className="grid grid-cols-2 gap-2 mt-1">
                    <select value={edgeFrom} onChange={(e) => setEdgeFrom(e.target.value)} className="rounded bg-axiom-bg border border-axiom-border px-2 py-1.5 text-sm">
                      <option value="">From</option>
                      {nodeIds.map((n) => <option key={n}>{n}</option>)}
                    </select>
                    <select value={edgeTo} onChange={(e) => setEdgeTo(e.target.value)} className="rounded bg-axiom-bg border border-axiom-border px-2 py-1.5 text-sm">
                      <option value="">To</option>
                      {nodeIds.map((n) => <option key={n}>{n}</option>)}
                    </select>
                  </div>
                  <button onClick={addEdge} className="mt-2 w-full px-3 py-1.5 rounded bg-axiom-border text-sm">
                    Add Edge
                  </button>
                </div>
                <p className="text-[11px] text-slate-500">
                  Tip: shift-click a node in the canvas to delete it.
                </p>
              </>
            )}

            <div className="border-t border-axiom-border pt-3 space-y-2">
              <button
                onClick={handleValidate}
                disabled={busy === 'validate' || dag.nodes.length === 0}
                className="w-full px-3 py-2 rounded-lg bg-axiom-border text-sm disabled:opacity-50"
              >
                {busy === 'validate' ? 'Validating…' : 'Validate DAG (acyclic)'}
              </button>
            </div>
          </div>

          <div className="rounded-xl border border-axiom-border bg-axiom-panel p-4 space-y-2">
            <label className="text-xs text-slate-400">Environments column</label>
            <select
              value={config.environmentsColumn || ''}
              onChange={(e) => setConfig({ ...config, environmentsColumn: e.target.value })}
              className="w-full rounded bg-axiom-bg border border-axiom-border px-2 py-1.5 text-sm"
            >
              <option value="">Auto-generate (k-means)</option>
              {columns.map((c) => <option key={c}>{c}</option>)}
            </select>
            <button
              onClick={handleRunAudit}
              disabled={busy === 'audit' || dag.nodes.length === 0}
              className="w-full px-3 py-2.5 rounded-lg bg-axiom-accent text-white font-medium text-sm disabled:opacity-50"
            >
              {busy === 'audit' ? 'Running audit…' : 'Use this DAG & Run Audit →'}
            </button>
          </div>

          <button onClick={onBack} className="w-full text-xs text-slate-400 hover:text-slate-200">
            ← Back to Upload
          </button>
        </div>
      </div>
    </div>
  )
}
