import { getBitrix24Auth } from './bitrix24'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || ''

export class ApiError extends Error {
  constructor(message, status, detail = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

export async function apiRequest(path, options = {}) {
  const auth = await getBitrix24Auth()

  const headers = new Headers({
    Accept: 'application/json',
    Authorization: `Bearer ${auth.accessToken}`,
    'X-Bitrix24-Member-Id': auth.memberId
  })

  const requestOptions = {
    method: options.method || 'GET',
    headers
  }

  if (options.body !== undefined) {
    headers.set('Content-Type', 'application/json')
    requestOptions.body = JSON.stringify(options.body)
  }

  let response

  try {
    response = await fetch(`${API_BASE_URL}${path}`, requestOptions)
  } catch {
    throw new ApiError(
      'Не удалось связаться с сервером. Проверьте подключение.',
      0
    )
  }

  if (response.status === 204) {
    return null
  }

  const contentType = response.headers.get('content-type') || ''

  let data = null

  if (contentType.includes('application/json')) {
    data = await response.json()
  } else {
    data = await response.text()
  }

  if (!response.ok) {
    const detail = data?.detail ?? data

    let message

    if (typeof detail === 'string') {
      message = detail
    } else if (Array.isArray(detail)) {
      message = detail
        .map((item) => item.msg || 'Ошибка проверки данных')
        .join('; ')
    } else {
      message = `Ошибка сервера: HTTP ${response.status}`
    }

    throw new ApiError(message, response.status, detail)
  }

  return data
}
