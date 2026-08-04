const API_BASE = '/api/v1'

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const token = localStorage.getItem('token')
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options?.headers as Record<string, string>),
  }
  if (token) headers['Authorization'] = `Bearer ${token}`

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    const detail = err.detail
    const message = typeof detail === 'string'
      ? detail
      : Array.isArray(detail)
        ? detail.map((d: any) => d.msg || d).join(', ')
        : res.statusText
    throw new Error(message || 'Erro na requisição')
  }
  return res.json()
}

export const api = {
  login: (email: string, password: string) =>
    request<{ access_token: string }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  getMe: () => request<any>('/auth/me'),

  getDashboard: () => request<any>('/dashboard/stats'),

  getInspections: (limit = 50) => request<any[]>(`/inspections?limit=${limit}`),

  getInspection: (id: number) => request<any>(`/inspections/${id}`),

  triggerInspection: (
    serialNumber?: string,
    recipeId?: number,
    opts?: { presenceThreshold?: number; maxDiffPercent?: number },
  ) =>
    request<any>('/inspections/trigger', {
      method: 'POST',
      body: JSON.stringify({
        serial_number: serialNumber,
        recipe_id: recipeId,
        presence_threshold: opts?.presenceThreshold,
        max_diff_percent: opts?.maxDiffPercent,
      }),
    }),

  updateAlignment: (recipeId: number, versionId: number, data: {
    method: string
    fiducials: { x: number; y: number; label: string }[]
  }) =>
    request<any>(`/recipes/${recipeId}/versions/${versionId}/alignment`, {
      method: 'PUT',
      body: JSON.stringify(data),
    }),

  getRecipes: () => request<any[]>('/recipes'),

  getRecipe: (recipeId: number) => request<any>(`/recipes/${recipeId}`),

  updateRecipe: (recipeId: number, data: { name?: string; description?: string }) =>
    request<any>(`/recipes/${recipeId}`, { method: 'PUT', body: JSON.stringify(data) }),

  deleteRecipe: (recipeId: number) =>
    request<{ deleted: boolean }>(`/recipes/${recipeId}`, { method: 'DELETE' }),

  getRecipeVersion: (recipeId: number, versionId: number) =>
    request<any>(`/recipes/${recipeId}/versions/${versionId}`),

  getProducts: () => request<any[]>('/products'),

  getModbusStatus: () => request<any>('/modbus/status'),

  modbusTrigger: () => request<any>('/modbus/trigger', { method: 'POST' }),

  modbusAck: () => request<any>('/modbus/ack', { method: 'POST' }),

  modbusReset: () => request<any>('/modbus/reset', { method: 'POST' }),

  getCameraStatus: () => request<any>('/cameras/status'),

  listCameras: (force = false) =>
    request<{ devices: { index: number; width: number; height: number }[] }>(
      `/cameras/list${force ? '?force=true' : ''}`,
    ),

  switchCamera: (camera_type: string, device_index = 1) =>
    request<any>('/cameras/switch', {
      method: 'POST',
      body: JSON.stringify({ camera_type, device_index }),
    }),

  startLiveView: () => request<any>('/cameras/live-view/start', { method: 'POST' }),

  stopLiveView: () => request<any>('/cameras/live-view/stop', { method: 'POST' }),

  getPreview: async (): Promise<Blob> => {
    const res = await fetch(`${API_BASE}/cameras/preview`)
    if (!res.ok) throw new Error('Preview indisponível')
    return res.blob()
  },

  captureFrame: async (): Promise<{ blob: Blob; width: number; height: number }> => {
    const res = await fetch(`${API_BASE}/cameras/capture`, { method: 'POST' })
    if (!res.ok) throw new Error('Falha na captura')
    return {
      blob: await res.blob(),
      width: Number(res.headers.get('X-Image-Width') || 0),
      height: Number(res.headers.get('X-Image-Height') || 0),
    }
  },

  createProduct: (data: { name: string; code: string; description?: string }) =>
    request<any>('/products', { method: 'POST', body: JSON.stringify(data) }),

  createRecipe: (data: { product_id: number; name: string; description?: string }) =>
    request<{ recipe_id: number; version_id: number }>('/recipes', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  captureReference: (recipeId: number, versionId: number) =>
    request<{ url: string; width: number; height: number }>(
      `/recipes/${recipeId}/versions/${versionId}/reference/capture`,
      { method: 'POST' },
    ),

  createROI: (recipeId: number, versionId: number, data: any) =>
    request<any>(`/recipes/${recipeId}/versions/${versionId}/rois`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  updateROI: (roiId: number, data: any) =>
    request<any>(`/rois/${roiId}`, { method: 'PUT', body: JSON.stringify(data) }),

  deleteROI: (roiId: number) =>
    request<{ deleted: boolean }>(`/rois/${roiId}`, { method: 'DELETE' }),

  publishRecipe: (recipeId: number, versionId: number) =>
    request<any>(`/recipes/${recipeId}/versions/${versionId}/publish`, { method: 'POST' }),

  activateRecipe: (recipeId: number) =>
    request<any>(`/recipes/${recipeId}/activate`, { method: 'POST' }),

  getAlignmentPreview: (recipeId: number) =>
    request<AlignmentPreview>(`/alignment/preview?recipe_id=${recipeId}`),

  getSystemStatus: () => request<any>('/system/status'),
}

export type AlignmentPreview = {
  aligned: boolean
  message: string
  rotation_deg: number
  capture_width: number
  capture_height: number
  board_corners: { x: number; y: number }[]
  rois: {
    id: number
    name: string
    color: string
    corners: { x: number; y: number }[]
  }[]
  recipe_id: number
  recipe_name: string
}

export type Inspection = {
  id: number
  inspection_uuid: string
  overall_result: string
  trigger_source: string
  serial_number: string | null
  total_time_ms: number | null
  started_at: string
  recipe_name: string | null
  product_name: string | null
  region_results: RegionResult[]
}

export type RegionResult = {
  id: number
  roi_name: string
  result: string
  message: string | null
  tool_results: ToolResult[]
}

export type ToolResult = {
  id: number
  tool_name: string
  tool_type: string
  result: string
  confidence: number | null
  diagnostic_message: string | null
  skipped: boolean
}

export type DashboardStats = {
  system_online: boolean
  camera_connected: boolean
  modbus_state: string
  active_recipe: string | null
  inspections_today: number
  ok_count: number
  nok_count: number
  fpy: number
  avg_time_ms: number
  recent_inspections: Inspection[]
}
