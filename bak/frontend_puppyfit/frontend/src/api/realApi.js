const BASE_HEADERS = {
    'Content-Type': 'application/json'
}

function getAuthHeaders() {
    const token = localStorage.getItem('token') || localStorage.getItem('admin-token')
    const headers = { ...BASE_HEADERS }
    if (token) {
        headers['Authorization'] = `Bearer ${token}`
    }
    return headers
}

function formatErrorMessage(errorData, status) {
    if (!errorData) return `HTTP ${status}`

    if (typeof errorData.message === 'string' && errorData.message) {
        return errorData.message
    }

    if (Array.isArray(errorData.detail) && errorData.detail.length > 0) {
        const first = errorData.detail[0]
        const field = Array.isArray(first.loc) ? first.loc[first.loc.length - 1] : ''
        if (field && first.msg) {
            return `${field}: ${first.msg}`
        }
        if (first.msg) {
            return first.msg
        }
    }

    if (typeof errorData.detail === 'string' && errorData.detail) {
        return errorData.detail
    }

    return `HTTP ${status}`
}

async function handleResponse(response) {
    if (!response.ok) {
        let errorData = null
        try {
            errorData = await response.json()
        } catch (e) {
            errorData = null
        }

        const err = new Error(formatErrorMessage(errorData, response.status))
        err.status = response.status
        err.data = errorData || {}
        throw err
    }

    return response.json()
}

export async function apiGet(url) {
    const response = await fetch(url, {
        method: 'GET',
        headers: getAuthHeaders()
    })
    return handleResponse(response)
}

export async function apiPost(url, body) {
    const response = await fetch(url, {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify(body ?? {})
    })
    return handleResponse(response)
}

export async function apiDelete(url) {
    const response = await fetch(url, {
        method: 'DELETE',
        headers: getAuthHeaders()
    })
    return handleResponse(response)
}

export default { get: apiGet, post: apiPost, delete: apiDelete }
