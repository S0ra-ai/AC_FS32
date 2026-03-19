import request from './index'

export function getTasks() {
    return request.get('/api/parent/tasks')
}

export function updateProfile(data) {
    return request.post('/api/parent/update', data)
}

export function uploadVoice(formData) {
    return request.post('/api/voice/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
    })
}
