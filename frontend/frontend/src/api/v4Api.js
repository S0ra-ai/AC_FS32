import { apiGet, apiPost } from './realApi'

function normalizeDevicePayload(device) {
    if (!device || typeof device !== 'object') return device

    const normalizedStatus = device.online_status || device.status || 'offline'
    return {
        ...device,
        status: normalizedStatus,
        online_status: normalizedStatus
    }
}

function normalizeDeviceListPayload(payload) {
    const list = Array.isArray(payload)
        ? payload
        : Array.isArray(payload?.devices)
            ? payload.devices
            : []

    return list.map(normalizeDevicePayload)
}

export async function getMyDevices() {
    const res = await apiGet('/api/device/my-devices')
    return {
        ...res,
        data: normalizeDeviceListPayload(res.data)
    }
}

export function bindMyDevice(deviceId) {
    return apiPost('/api/device/bind', {
        device_id: deviceId
    })
}

export function getVoiceCommands() {
    return apiGet('/api/voice/commands')
}

export function testVoiceService(text = '测试语音') {
    return apiPost('/api/voice/test', { text })
}

export function sendVoiceCommand({ text, deviceId, userId, language = 'zh' }) {
    return apiPost('/api/voice/command', {
        text,
        device_id: deviceId,
        user_id: userId,
        language
    })
}

export function updateTeacherProfile(data) {
    return apiPost('/api/teacher/update', data)
}

export function updateTeacherScore({ recordId, exerciseType, newScore, reason }) {
    return apiPost('/api/teacher/update_score', {
        record_id: recordId,
        exercise_type: exerciseType,
        new_score: newScore,
        reason
    })
}

