import axios from 'axios';

const API_BASE_URL = '/api';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

const responseCache = new Map();

const cachedGet = (key, request, ttlMs = 300000) => {
  const now = Date.now();
  const cached = responseCache.get(key);
  if (cached && cached.expiresAt > now) return cached.promise;

  const promise = request().catch((error) => {
    responseCache.delete(key);
    throw error;
  });
  responseCache.set(key, { promise, expiresAt: now + ttlMs });
  return promise;
};

// ─── Interceptor: attach JWT token if present ───
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('auth_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// ─── Auth ────────────────────────────────────
export const authAPI = {
  /** POST /users/login → { access_token, token_type, user_id } */
  login: (email, password) =>
    api.post('/users/login', { email, password }),
};

// ─── Users (Admin) ───────────────────────────
export const usersAPI = {
  list: () =>
    api.get('/users/list'),

  create: (data) =>
    api.post('/users/create', data),

  changeRole: (userId, newRole) =>
    api.put(`/users/${userId}/role`, { new_role: newRole }),

  delete: (userId) =>
    api.delete(`/users/delete/${userId}`),

  assignStation: (userId, stationId, auditTypeId) =>
    api.post('/users/assign-station', {
      user_id: userId,
      station_id: stationId,
      audit_type_id: auditTypeId,
    }),

  removeAssignment: (userId, stationId, auditTypeId) =>
    api.delete('/users/remove-assignment', {
      data: {
        user_id: userId,
        station_id: stationId,
        audit_type_id: auditTypeId,
      },
    }),
};

// ─── Catalogs ────────────────────────────────
export const catalogAPI = {
  getStatuses: () =>
    cachedGet('catalog:statuses', () => api.get('/catalog/statuses')),

  getStations: () =>
    cachedGet('catalog:stations', () => api.get('/catalog/stations')),

  getAuditTypes: () =>
    cachedGet('catalog:audit-types', () => api.get('/catalog/audit-types')),

  getSchedules: (stationId, auditTypeId) =>
    cachedGet(
      `catalog:schedules:${stationId}:${auditTypeId}`,
      () => api.get(`/catalog/schedules/${stationId}/${auditTypeId}`),
      60000,
    ),

  getAssignments: () =>
    api.get('/catalog/assignments'),
};

// ─── Audit ───────────────────────────────────
export const auditAPI = {
  /** POST /audit/list – body: AuditFilterRequest */
  list: (filters) =>
    api.post('/audit/list', filters),

  page: (filters, config = {}) =>
    api.post('/audit/page', filters, config),

  statistics: (filters) =>
    api.post('/audit/statistics', filters),

  exportPreview: (filters) =>
    api.post('/audit/export-preview', filters),

  exportExcel: (filters) =>
    api.post('/audit/export-excel', filters, { responseType: 'blob' }),

  clearSamples: () =>
    api.delete('/audit/samples'),

  automaticProcessingStatus: () =>
    api.get('/audit/automatic-processing/status'),

  /** GET /audit/{id}/details → InspectionDetailResponse */
  getDetails: (inspectionId) =>
    api.get(`/audit/${inspectionId}/details`),

  /** PUT /audit/{id}/correct – body: InspectionCorrectionRequest */
  correct: (inspectionId, data) =>
    api.put(`/audit/${inspectionId}/correct`, data),

  slots: (stationId, auditTypeId, inspectionDate) =>
    api.get('/audit/slots', {
      params: {
        station_id: stationId,
        audit_type_id: auditTypeId,
        inspection_date: inspectionDate,
      },
    }),

  /** POST /audit/execute/{station_id}/{audit_type_id} – body: { date, hour? } */
  executeHour: (stationId, auditTypeId, date, hour) =>
    api.post(`/audit/execute/${stationId}/${auditTypeId}`, { date, hour }),

  /** POST /audit/execute-full-day/{station_id}/{audit_type_id} – body: { date } */
  executeFullDay: (stationId, auditTypeId, date) =>
    api.post(`/audit/execute-full-day/${stationId}/${auditTypeId}`, { date }),
};



export default api;
