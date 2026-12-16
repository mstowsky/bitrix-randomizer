<script setup>
import { computed, onMounted, ref } from 'vue'
import { generatorsApi } from '../services/generators'
import { robotSettingsApi } from '../services/robotSettings'
import { getRobotPlacementOptions, saveRobotPlacementProperties } from '../services/robotPlacement'

const ROBOT_TYPES = {
  randomizer_number: 'number',
  randomizer_text: 'text'
}

const loading = ref(true)
const saving = ref(false)
const errorMessage = ref('')
const successMessage = ref('')

const robotType = ref(null)
const generators = ref([])
const dealFields = ref([])

const selectedGeneratorId = ref('')
const selectedTargetField = ref('')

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

  try {
    // Получаем параметры текущего размещения робота.
    const options = await getRobotPlacementOptions()

    robotType.value = ROBOT_TYPES[options.code]

    if (!robotType.value) {
      throw new Error('Не удалось определить тип CRM-робота.')
    }

    // Восстанавливаем ранее сохранённые значения.
    const currentValues = options.current_values || {}

    selectedGeneratorId.value = currentValues.generator_id ? String(currentValues.generator_id) : ''

    selectedTargetField.value = currentValues.target_field || ''

    // Загружаем генераторы и поля сделки.
    const [generatorResult, fieldResult] = await Promise.all([
      generatorsApi.list(),
      robotSettingsApi.listDealFields()
    ])

    generators.value = Array.isArray(generatorResult) ? generatorResult : []
    dealFields.value = Array.isArray(fieldResult) ? fieldResult : []

    // Если ранее выбранный генератор больше недоступен,
    // не подменяем его автоматически.
  } catch (error) {
    errorMessage.value = error.message || 'Не удалось загрузить настройки робота.'
  } finally {
    loading.value = false
  }
}

async function saveSettings() {
  if (saving.value || !isReady.value) {
    return
  }

  saving.value = true
  errorMessage.value = ''
  successMessage.value = ''

  try {
    await saveRobotPlacementProperties({
      generator_id: selectedGeneratorId.value,
      target_field: selectedTargetField.value
    })

    successMessage.value = 'Настройки робота успешно сохранены.'
  } catch (error) {
    errorMessage.value = error.message || 'Не удалось сохранить настройки робота.'
  } finally {
    saving.value = false
  }
}

onMounted(loadSettings)
</script>

<template>
  <section class="flex h-full min-h-0 flex-col gap-6 overflow-y-auto pb-6">
    <div>
      <h1 class="text-2xl font-semibold text-default">Настройка CRM-робота</h1>

      <p class="mt-1 text-sm text-description">
        Выберите генератор и поле сделки, в которое будет записан результат.
      </p>
    </div>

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

      <B24Card v-else class="shrink-0">
        <form class="space-y-6" @submit.prevent="saveSettings">
          <!-- Тип робота -->
          <div class="space-y-2">
            <label class="block text-sm font-medium text-default"> Тип генератора </label>

            <div class="text-sm text-default">
              {{ robotType === 'number' ? 'Случайное число' : 'Случайный текст' }}
            </div>

            <p class="text-xs text-description">
              Тип определяется автоматически и не может быть изменён.
            </p>
          </div>

          <!-- Выбор генератора -->
          <div class="space-y-2 border-t border-muted pt-5">
            <label for="robot-generator" class="block text-sm font-medium text-default">
              Генератор
            </label>

            <select
              id="robot-generator"
              v-model="selectedGeneratorId"
              required
              class="w-full max-w-xl rounded-lg border border-muted bg-transparent px-3 py-2 text-sm text-default outline-none focus:border-(--ui-color-accent-main-primary)"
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

            <p v-if="availableGenerators.length === 0" class="text-sm text-description">
              Нет доступных генераторов этого типа. Создайте генератор в основном приложении.
            </p>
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

          <!-- Сообщения -->
          <div
            v-if="successMessage"
            class="rounded-lg border border-(--ui-color-accent-main-success) p-4"
          >
            <p class="text-sm text-default">
              {{ successMessage }}
            </p>
          </div>

          <div
            v-if="errorMessage"
            class="rounded-lg border border-(--ui-color-accent-main-alert) p-4"
          >
            <p class="text-sm text-default">
              {{ errorMessage }}
            </p>
          </div>

          <!-- Сохранение -->
          <div class="flex justify-end border-t border-muted pt-5">
            <B24Button
              type="submit"
              color="air-primary"
              :loading="saving"
              :disabled="saving || !isReady"
            >
              Сохранить
            </B24Button>
          </div>
        </form>
      </B24Card>
    </template>
  </section>
</template>
