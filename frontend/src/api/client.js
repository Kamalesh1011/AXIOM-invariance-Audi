import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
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
export const exportAuditUrl = (auditId) => `/api/audit/${auditId}/export`

// ---- Simulate ----
export const runShift = (payload) => api.post('/simulate/run', payload)

export default api
