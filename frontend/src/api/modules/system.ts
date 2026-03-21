import http from '../request'

export const systemApi = {
  getStatus: () =>
    http.get('/api/system/status'),

  getPerformance: () =>
    http.get('/api/system/performance'),

  getModules: () =>
    http.get('/api/system/modules'),

  getConfig: () =>
    http.get('/api/system/config'),

  updateConfig: (data: any) =>
    http.put('/api/system/config', data),

  getHal: () =>
    http.get('/api/system/hal'),

  shutdown: (data?: { graceful?: boolean; timeout?: number }) =>
    http.post('/api/system/shutdown', data),
}
