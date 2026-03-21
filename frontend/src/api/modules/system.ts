import http from '../request'

export const systemApi = {
  getStatus: () =>
    http.get('/api/status'),

  getPerformance: () =>
    http.get('/api/performance'),

  getModules: () =>
    http.get('/api/modules'),

  getConfig: () =>
    http.get('/api/system/config'),

  updateConfig: (data: any) =>
    http.put('/api/system/config', data),

  getHal: () =>
    http.get('/api/hal'),

  shutdown: (data?: { graceful?: boolean; timeout?: number }) =>
    http.post('/api/system/shutdown', data),
}
