import { initializeB24Frame } from '@bitrix24/b24jssdk'

let initializationPromise = null

// Инициализируем Bitrix24 Placement SDK один раз.
export function initializeRobotPlacement() {
  if (!initializationPromise) {
    initializationPromise = initializeB24Frame().catch((error) => {
      initializationPromise = null
      throw error
    })
  }

  return initializationPromise
}

// Получаем параметры текущего размещения робота.
export async function getRobotPlacementOptions() {
  const b24 = await initializeRobotPlacement()
  const options = b24.placement.options

  if (!options) {
    throw new Error('Bitrix24 не передал параметры размещения робота.')
  }

  return options
}

// Сохраняем значения свойств робота в Bitrix24.
export async function saveRobotPlacementProperties(properties) {
  const b24 = await initializeRobotPlacement()

  await b24.placement.call('setPropertyValue', properties)
}
