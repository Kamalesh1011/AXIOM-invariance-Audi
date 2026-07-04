import axios from 'axios'

// In production (Vercel), the backend runs on Render.
// In development, the Vite proxy forwards /api to localhost:8000.
const baseURL = import.meta.env.VITE_API_BASE_URL || '/api'

const api = axios.create({
  baseURL,
  timeout: 120000,
})

// ---- Upload ----
export const uploadModel = (file) => {
  const form = new FormData()
  form.append('file', file)
  return api.post('/upload/model', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}

export const uploadDataset = (file, sessionId) => {
  const form = new FormData()
  form.append('file', file)
  return api.post('/upload/dataset', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    params: { session_id: sessionId },
  })
}

// ---- DAG ----
export const inferDag = (payload) => api.post('/dag/infer', payload)
export const saveDag = (payload) => api.post('/dag/save', payload)
export const getDag = (sessionId) => api.get(`/dag/${sessionId}`)

// ---- Audit ----
export const runAudit = (payload) => api.post('/audit/run', payload)
export const getAudit = (auditId) => api.get(`/audit/${auditId}`)
export const exportAuditUrl = (auditId) => `${baseURL}/audit/${auditId}/export`

// ---- Simulate ----
export const runShift = (payload) => api.post('/simulate/run', payload)

export default api
