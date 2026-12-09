let initializationPromise = null

function isValidAuth(auth) {
  return Boolean(
    auth &&
    typeof auth.access_token === 'string' &&
    auth.access_token &&
    typeof auth.member_id === 'string' &&
    auth.member_id
  )
}

export function initializeBitrix24() {
  if (initializationPromise) {
    return initializationPromise
  }

  initializationPromise = new Promise((resolve, reject) => {
    const bx24 = window.BX24

    if (!bx24 || typeof bx24.init !== 'function') {
      reject(
        new Error(
          'Bitrix24 SDK недоступен. Откройте приложение внутри портала Bitrix24.'
        )
      )
      return
    }

    const timeout = window.setTimeout(() => {
      reject(
        new Error(
          'Не удалось инициализировать Bitrix24. Проверьте, что приложение открыто внутри портала.'
        )
      )
    }, 10000)

    try {
      bx24.init(() => {
        window.clearTimeout(timeout)
        resolve(bx24)
      })
    } catch {
      window.clearTimeout(timeout)
      reject(new Error('Ошибка инициализации Bitrix24 SDK.'))
    }
  })

  return initializationPromise
}

function refreshBitrix24Auth(bx24) {
  return new Promise((resolve, reject) => {
    const timeout = window.setTimeout(() => {
      reject(new Error('Истекло время ожидания авторизации Bitrix24.'))
    }, 15000)

    try {
      bx24.refreshAuth((auth) => {
        window.clearTimeout(timeout)

        if (!isValidAuth(auth)) {
          reject(new Error('Bitrix24 не вернул данные авторизации.'))
          return
        }

        resolve(auth)
      })
    } catch {
      window.clearTimeout(timeout)
      reject(new Error('Не удалось обновить авторизацию Bitrix24.'))
    }
  })
}

export async function getBitrix24Auth() {
  const bx24 = await initializeBitrix24()

  let auth = bx24.getAuth()

  if (!isValidAuth(auth)) {
    auth = await refreshBitrix24Auth(bx24)
  }

  if (!isValidAuth(auth)) {
    throw new Error('Отсутствуют необходимые данные авторизации.')
  }

  return {
    accessToken: auth.access_token,
    memberId: auth.member_id
  }
}

export async function getBitrix24UserOption(name) {
  const bx24 = await initializeBitrix24()

  if (
    !bx24.userOption ||
    typeof bx24.userOption.get !== 'function'
  ) {
    return undefined
  }

  return bx24.userOption.get(name)
}

export async function setBitrix24UserOption(name, value) {
  const bx24 = await initializeBitrix24()

  if (
    !bx24.userOption ||
    typeof bx24.userOption.set !== 'function'
  ) {
    throw new Error('Хранилище пользовательских настроек Bitrix24 недоступно.')
  }

  bx24.userOption.set(name, value)
}
