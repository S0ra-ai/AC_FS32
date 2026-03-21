// Achievement API — 成就系统接口
import http from '../request'

export const achievementApi = {
  getMyAchievements: () => http.get('/api/achievements'),
  getAvailable: () => http.get('/api/achievements/available'),
  checkAchievements: () => http.post('/api/achievements/check'),
}
