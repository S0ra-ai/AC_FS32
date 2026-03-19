import request from './index'

export function getStudents() {
    return request.get('/api/teacher/students')
}

export function publishTask(data) {
    return request.post('/api/teacher/publish_task', data)
}

export function updateScore(data) {
    return request.post('/api/teacher/update_score', {
        record_id: data.recordId,
        exercise_type: data.exerciseType,
        new_score: data.newScore,
        reason: data.reason
    })
}

export function updateProfile(data) {
    return request.post('/api/teacher/update', data)
}
