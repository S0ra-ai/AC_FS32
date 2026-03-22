import http from '../request'

export const mapApi = {
  list: () =>
    http.get<any[]>('/api/maps'),

  getImage: (id: string) => {
    const baseUrl = uni.getStorageSync('api_base_url') || 'http://localhost:8000'
    return `${baseUrl}/api/maps/${id}/image`
  },

  remove: (id: string) =>
    http.del(`/api/maps/${id}`),
}
