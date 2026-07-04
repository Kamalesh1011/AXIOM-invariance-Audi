import { useRef, useState } from 'react'
import { uploadModel, uploadDataset } from '../api/client.js'

export default function Upload({
  sessionId,
  setSessionId,
  modelMeta,
  setModelMeta,
  datasetMeta,
  setDatasetMeta,
  config,
  setConfig,
  onContinue,
}) {
  const [busy, setBusy] = useState(null) // 'model' | 'dataset' | null
  const [error, setError] = useState(null)
  const modelInput = useRef(null)
  const dataInput = useRef(null)

  const handleModel = async (file) => {
    if (!file) return
    setError(null)
    setBusy('model')
    try {
      const { data } = await uploadModel(file)
      setSessionId(data.session_id)
      setModelMeta({ features: data.features, modelType: data.model_type, count: data.feature_count })
    } catch (e) {
      setError(e.response?.data?.detail || e.message)
    } finally {
      setBusy(null)
    }
  }

  const handleDataset = async (file) => {
    if (!file || !sessionId) {
      setError('Upload a model first to create a session.')
      return
    }
    setError(null)
    setBusy('dataset')
    try {
      const { data } = await uploadDataset(file, sessionId)
      setDatasetMeta({ columns: data.columns, shape: data.shape, preview: data.preview })
    } catch (e) {
      setError(e.response?.data?.detail || e.message)
    } finally {
      setBusy(null)
    }
  }

  const columns = datasetMeta?.columns || []
  const canContinue = sessionId && modelMeta && datasetMeta && config.targetColumn

  return (
    <div className="space-y-6">
      <SectionTitle
        step="Step 1"
        title="Upload model + dataset"
        subtitle="Provide a trained model and the dataset it was evaluated on. AXIOM never uses LLMs — only causal ML and statistical inference."
      />

      {error && (
        <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-300">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <DropZone
          title="Model"
          accept=".pkl,.pickle,.pt,.pth"
          hint=".pkl (sklearn / xgboost) or .pt (PyTorch)"
          busy={busy === 'model'}
          onFile={handleModel}
          inputRef={modelInput}
          done={!!modelMeta}
          doneContent={
            <div className="space-y-2">
              <Badge text={modelMeta?.modelType} />
              <div className="text-xs text-slate-400">
                {modelMeta?.count} features detected
              </div>
              <div className="flex flex-wrap gap-1.5">
                {modelMeta?.features.map((f) => (
                  <span key={f} className="text-[11px] px-2 py-0.5 rounded bg-axiom-bg border border-axiom-border text-slate-300">
                    {f}
                  </span>
                ))}
              </div>
            </div>
          }
        />

        <DropZone
          title="Dataset"
          accept=".csv"
          hint=".csv with the model's input features + target"
          busy={busy === 'dataset'}
          onFile={handleDataset}
          inputRef={dataInput}
          disabled={!sessionId}
          done={!!datasetMeta}
          doneContent={
            <div className="space-y-2">
              <div className="text-xs text-slate-400">
                Shape: <span className="font-mono text-slate-200">{datasetMeta?.shape.join(' × ')}</span>
              </div>
              <div className="max-h-40 overflow-auto rounded border border-axiom-border">
                <table className="w-full text-xs">
                  <thead className="bg-axiom-bg/60 text-slate-400">
                    <tr>
                      <th className="text-left px-2 py-1">column</th>
                      <th className="text-left px-2 py-1">dtype</th>
                      <th className="text-right px-2 py-1">unique</th>
                    </tr>
                  </thead>
                  <tbody>
                    {columns.map((c) => (
                      <tr key={c.name} className="border-t border-axiom-border">
                        <td className="px-2 py-1 text-slate-200">{c.name}</td>
                        <td className="px-2 py-1 text-slate-400 font-mono">{c.dtype}</td>
                        <td className="px-2 py-1 text-right font-mono text-slate-300">{c.unique}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          }
        />
      </div>

      {/* Configuration */}
      <div className="rounded-xl border border-axiom-border bg-axiom-panel p-5">
        <h3 className="font-semibold mb-3">Configuration</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <Select
            label="Target column"
            value={config.targetColumn || ''}
            onChange={(v) => setConfig({ ...config, targetColumn: v })}
            options={columns.map((c) => c.name)}
            placeholder="Select target column"
          />
          <div>
            <Select
              label="Environments column (optional)"
              value={config.environmentsColumn || ''}
              onChange={(v) => setConfig({ ...config, environmentsColumn: v })}
              options={columns.map((c) => c.name)}
              placeholder="Auto-generate synthetic environments"
              allowNone
            />
            <p className="text-[11px] text-slate-500 mt-1.5 leading-relaxed">
              Environments are different contexts your model is deployed in — e.g. different
              hospitals, regions, or time periods. Leave blank to auto-generate synthetic
              environments via k-means clustering.
            </p>
          </div>
        </div>
      </div>

      <div className="flex justify-end">
        <button
          disabled={!canContinue}
          onClick={onContinue}
          className="px-5 py-2.5 rounded-lg bg-axiom-accent text-white font-medium disabled:opacity-40 disabled:cursor-not-allowed hover:bg-indigo-500 transition"
        >
          Continue to DAG Editor →
        </button>
      </div>
    </div>
  )
}

function SectionTitle({ step, title, subtitle }) {
  return (
    <div>
      <div className="text-xs font-semibold text-axiom-accent uppercase tracking-wider">{step}</div>
      <h2 className="text-2xl font-bold mt-1">{title}</h2>
      <p className="text-sm text-slate-400 mt-1 max-w-2xl">{subtitle}</p>
    </div>
  )
}

function Badge({ text }) {
  return (
    <span className="inline-block text-[11px] px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-300 font-mono">
      {text}
    </span>
  )
}

function DropZone({ title, accept, hint, busy, onFile, inputRef, disabled, done, doneContent }) {
  const [drag, setDrag] = useState(false)
  return (
    <div
      onDragOver={(e) => {
        e.preventDefault()
        setDrag(true)
      }}
      onDragLeave={() => setDrag(false)}
      onDrop={(e) => {
        e.preventDefault()
        setDrag(false)
        if (!disabled) onFile(e.dataTransfer.files[0])
      }}
      className={`rounded-xl border-2 border-dashed p-5 min-h-[180px] transition ${
        disabled
          ? 'border-axiom-border opacity-50'
          : drag
          ? 'border-axiom-accent bg-axiom-accent/10'
          : 'border-axiom-border bg-axiom-panel hover:border-axiom-accent/60'
      }`}
    >
      <div className="flex items-center justify-between mb-3">
        <h3 className="font-semibold">{title}</h3>
        <span className="text-[11px] text-slate-500">{hint}</span>
      </div>
      <input
        ref={inputRef}
        type="file"
        accept={accept}
        className="hidden"
        onChange={(e) => onFile(e.target.files[0])}
      />
      {done ? (
        doneContent
      ) : (
        <button
          disabled={disabled || busy}
          onClick={() => inputRef.current?.click()}
          className="w-full h-24 rounded-lg border border-axiom-border bg-axiom-bg/40 text-sm text-slate-400 hover:text-slate-200 hover:bg-axiom-bg/70 transition flex items-center justify-center"
        >
          {busy ? 'Working…' : disabled ? 'Upload a model first' : 'Click or drag a file here'}
        </button>
      )}
      {done && (
        <button
          onClick={() => inputRef.current?.click()}
          className="mt-3 text-xs text-axiom-accent hover:underline"
        >
          Replace file
        </button>
      )}
    </div>
  )
}

function Select({ label, value, onChange, options, placeholder, allowNone }) {
  return (
    <label className="block">
      <span className="text-xs text-slate-400">{label}</span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="mt-1 w-full rounded-lg bg-axiom-bg border border-axiom-border px-3 py-2 text-sm text-slate-200 focus:outline-none focus:ring-1 focus:ring-axiom-accent"
      >
        <option value="">{placeholder}</option>
        {allowNone && <option value="">(auto-generate)</option>}
        {options.map((o) => (
          <option key={o} value={o}>
            {o}
          </option>
        ))}
      </select>
    </label>
  )
}
