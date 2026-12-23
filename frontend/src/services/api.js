import { getBitrix24Auth } from './bitrix24'

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || (import.meta.env.PROD ? '/randomizer' : '')

export class ApiError extends Error {
  constructor(message, status, detail = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

/**
 * Wait until the initial Bitrix24 application installation is complete.
 */
export async function waitForInstallationReady({ timeoutMs = 30000, intervalMs = 1000 } = {}) {
  const auth = await getBitrix24Auth()

  const deadline = Date.now() + timeoutMs

  while (Date.now() < deadline) {
    let response

    try {
      const params = new URLSearchParams({
        member_id: auth.memberId
      })

      response = await fetch(`${API_BASE_URL}/install/status?${params.toString()}`)
    } catch {
      throw new ApiError('Не удалось проверить состояние установки приложения.', 0)
    }

    if (!response.ok) {
      throw new ApiError('Не удалось проверить состояние установки приложения.', response.status)
    }

    const data = await response.json()

    if (data.ready === true) {
      return
    }

    await new Promise((resolve) => {
      window.setTimeout(resolve, intervalMs)
    })
  }

  throw new ApiError('Установка приложения ещё не завершена. Попробуйте повторить попытку.', 408)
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
    throw new ApiError('Не удалось связаться с сервером. Проверьте подключение.', 0)
  }

  if (response.status === 204) {
    return null
  }

  const contentType = response.headers.get('content-type') || ''

  const data = contentType.includes('application/json')
    ? await response.json()
    : await response.text()

  if (!response.ok) {
    const detail = data?.detail ?? data

    let message

    if (typeof detail === 'string') {
      message = detail
    } else if (Array.isArray(detail)) {
      message = detail.map((item) => item.msg || 'Ошибка проверки данных').join('; ')
    } else {
      message = `Ошибка сервера: HTTP ${response.status}`
    }

    throw new ApiError(message, response.status, detail)
  }

  return data
}
