<script setup>
import { computed, onMounted, ref } from 'vue'
import { generatorsApi } from '../services/generators'
import { robotSettingsApi } from '../services/robotSettings'
import {
  getRobotPlacementOptions,
  saveRobotPlacementProperties,
  initializeRobotPlacement
} from '../services/robotPlacement'

const ROBOT_TYPES = {
  randomizer_number: 'number',
  randomizer_text: 'text'
}

const loading = ref(true)
const saving = ref(false)
const errorMessage = ref('')

const robotType = ref(null)
const generators = ref([])
const dealFields = ref([])

const selectedGeneratorId = ref('')
const selectedTargetField = ref('')

// Режим записи в множественное поле.
// По умолчанию заменяем существующие значения.
const selectedMultipleFieldMode = ref('overwrite')

const generatorDeleted = ref(false)
const generatorResetError = ref('')

const availableGenerators = computed(() =>
  generators.value.filter((generator) => generator.type === robotType.value)
)

const isReady = computed(
  () =>
    Boolean(selectedGeneratorId.value) &&
    Boolean(selectedTargetField.value) &&
    availableGenerators.value.length > 0 &&
    dealFields.value.length > 0
)

async function loadSettings() {
  loading.value = true
  errorMessage.value = ''
  generatorResetError.value = ''
  generatorDeleted.value = false

  try {
    const options = await getRobotPlacementOptions()

    robotType.value = ROBOT_TYPES[options.code]

    if (!robotType.value) {
      throw new Error('Не удалось определить тип CRM-робота.')
    }

    const currentValues = options.current_values || {}

    selectedMultipleFieldMode.value =
      currentValues.multiple_field_mode === 'append' ? 'append' : 'overwrite'

    selectedGeneratorId.value = currentValues.generator_id ? String(currentValues.generator_id) : ''

    selectedTargetField.value = currentValues.target_field || ''

    const [generatorResult, fieldResult] = await Promise.all([
      generatorsApi.list(),
      robotSettingsApi.listDealFields()
    ])

    generators.value = Array.isArray(generatorResult) ? generatorResult : []
    dealFields.value = Array.isArray(fieldResult) ? fieldResult : []

    // Проверяем, существует ли ранее выбранный генератор.
    if (
      selectedGeneratorId.value &&
      !availableGenerators.value.some(
        (generator) => String(generator.id) === selectedGeneratorId.value
      )
    ) {
      selectedGeneratorId.value = ''
      generatorDeleted.value = true

      // Сбрасываем удалённый генератор в свойствах размещения Bitrix24.
      try {
        await saveRobotPlacementProperties({
          generator_id: ''
        })
      } catch {
        generatorResetError.value =
          'Не удалось автоматически сбросить удалённый генератор. ' +
          'После выбора нового генератора сохраните настройки робота.'
      }
    }
  } catch (error) {
    errorMessage.value = error.message || 'Не удалось загрузить настройки робота.'
  } finally {
    loading.value = false
  }
}

// Передаём выбранные значения Bitrix24.
// Окончательное сохранение выполняется стандартной кнопкой Bitrix24.
async function updatePlacementProperties() {
  if (saving.value || !isReady.value) {
    return
  }

  saving.value = true
  errorMessage.value = ''

  try {
    await saveRobotPlacementProperties({
      generator_id: selectedGeneratorId.value,
      target_field: selectedTargetField.value,
      multiple_field_mode: selectedMultipleFieldMode.value
    })
  } catch (error) {
    errorMessage.value = error.message || 'Не удалось передать настройки робота в Bitrix24.'
  } finally {
    saving.value = false
  }
}

onMounted(loadSettings)

// Открываем основное приложение Bitrix Randomizer в отдельном слайдере.
async function openMainApplication() {
  try {
    // Перед вызовом метода убеждаемся, что SDK Bitrix24 инициализирован.
    await initializeRobotPlacement()

    if (typeof window.BX24?.openApplication !== 'function') {
      throw new Error('Функция открытия приложения Bitrix24 недоступна.')
    }

    window.BX24.openApplication({}, async () => {
      // После закрытия основного приложения обновляем настройки робота.
      await loadSettings()
    })
  } catch (error) {
    errorMessage.value = error.message || 'Не удалось открыть основное приложение.'
  }
}
</script>

<template>
  <section class="flex flex-col gap-3 pb-2">
    <B24Card v-if="loading">
      <div class="flex items-center justify-center gap-3 py-12">
        <div
          class="h-6 w-6 animate-spin rounded-full border-2 border-current border-r-transparent"
        />
        <span class="text-sm text-description"> Загружаем настройки... </span>
      </div>
    </B24Card>

    <template v-else>
      <B24Card v-if="errorMessage" class="border border-(--ui-color-accent-main-alert)">
        <p class="text-sm text-default">
          {{ errorMessage }}
        </p>

        <B24Button class="mt-3" size="sm" color="air-secondary-no-accent" @click="loadSettings">
          Повторить
        </B24Button>
      </B24Card>

      <B24Card v-else>
        <div class="space-y-6">
          <!-- Выбор генератора -->
          <div class="space-y-2">
            <label for="robot-generator" class="block text-sm font-medium text-default">
              Генератор
            </label>

            <p v-if="generatorDeleted" class="text-sm text-(--ui-color-accent-main-alert)">
              Ранее выбранный генератор был удалён или больше недоступен. Выберите другой генератор.
            </p>

            <p v-if="generatorResetError" class="text-sm text-(--ui-color-accent-main-alert)">
              {{ generatorResetError }}
            </p>

            <select
              id="robot-generator"
              v-model="selectedGeneratorId"
              required
              class="w-full max-w-xl rounded-lg border border-muted bg-transparent px-3 py-2 text-sm text-default outline-none focus:border-(--ui-color-accent-main-primary)"
              @change="updatePlacementProperties"
            >
              <option value="" disabled>Выберите генератор</option>

              <option
                v-for="generator in availableGenerators"
                :key="generator.id"
                :value="String(generator.id)"
              >
                {{ generator.name }}
              </option>
            </select>

            <div v-if="availableGenerators.length === 0" class="space-y-1">
              <p class="text-sm text-description">Нет доступных генераторов этого типа.</p>

              <button
                type="button"
                class="text-sm text-(--ui-color-accent-main-link) underline underline-offset-2 hover:opacity-80"
                @click="openMainApplication"
              >
                Открыть приложение
              </button>
            </div>
          </div>

          <!-- Выбор поля сделки -->
          <div class="space-y-2 border-t border-muted pt-5">
            <label for="robot-target-field" class="block text-sm font-medium text-default">
              Поле сделки для записи результата
            </label>

            <select
              id="robot-target-field"
              v-model="selectedTargetField"
              required
              class="w-full max-w-xl rounded-lg border border-muted bg-transparent px-3 py-2 text-sm text-default outline-none focus:border-(--ui-color-accent-main-primary)"
              @change="updatePlacementProperties"
            >
              <option value="" disabled>Выберите поле сделки</option>

              <option v-for="field in dealFields" :key="field.name" :value="field.name">
                {{ field.label }} ({{ field.name }})
              </option>
            </select>

            <p v-if="dealFields.length === 0" class="text-sm text-description">
              В Bitrix24 не найдено доступных полей сделки.
            </p>
          </div>

          <!-- Настройка записи в множественное поле -->
          <div class="space-y-2 border-t border-muted pt-5">
            <p class="text-sm font-medium text-default">Если поле множественное:</p>

            <div class="flex flex-wrap gap-6">
              <label class="flex items-center gap-2 text-sm text-default cursor-pointer">
                <input
                  v-model="selectedMultipleFieldMode"
                  type="radio"
                  name="multiple-field-mode"
                  value="overwrite"
                  @change="updatePlacementProperties"
                />
                Перезаписать
              </label>

              <label class="flex items-center gap-2 text-sm text-default cursor-pointer">
                <input
                  v-model="selectedMultipleFieldMode"
                  type="radio"
                  name="multiple-field-mode"
                  value="append"
                  @change="updatePlacementProperties"
                />
                Добавить
              </label>
            </div>
          </div>

          <p v-if="saving" class="text-xs text-description">Передаём настройки в Bitrix24...</p>
        </div>
      </B24Card>
    </template>
  </section>
</template>
