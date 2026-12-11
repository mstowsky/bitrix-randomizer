<script setup>
import { computed, onMounted, ref } from 'vue'
import { generatorsApi } from '../services/generators'
import { getBitrix24UserOption, setBitrix24UserOption } from '../services/bitrix24'
import { useRouter } from 'vue-router'

const VIEW_OPTION = 'randomizer_generators_view'

const generators = ref([])
const loading = ref(true)
const errorMessage = ref('')
const canRetryLoad = ref(false)
const successMessage = ref('')
const actionInProgress = ref(null)
const viewMode = ref('table')
const router = useRouter()

const isEmpty = computed(() => {
  return !loading.value && !errorMessage.value && generators.value.length === 0
})

function getTypeLabel(type) {
  return type === 'number' ? 'Число' : 'Текст'
}

function getConfigDescription(generator) {
  if (generator.type === 'number') {
    const config = generator.config

    return `От ${config.min_value} до ${config.max_value}`
  }

  const config = generator.config

  return `Длина: ${config.length} символов`
}

function formatDate(value) {
  if (!value) {
    return '—'
  }

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) {
    return '—'
  }

  return new Intl.DateTimeFormat('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  }).format(date)
}

async function loadViewPreference() {
  try {
    const savedMode = await getBitrix24UserOption(VIEW_OPTION)

    if (savedMode === 'table' || savedMode === 'cards') {
      viewMode.value = savedMode
    }
  } catch {
    // Если приложение открыто вне Bitrix24,
    // используем представление по умолчанию.
  }
}

async function changeView(mode) {
  viewMode.value = mode

  try {
    await setBitrix24UserOption(VIEW_OPTION, mode)
  } catch {
    // Не удалось сохранить настройки представления.
    // Текущее представление продолжает работать.
  }
}

async function loadGenerators() {
  loading.value = true
  errorMessage.value = ''
  successMessage.value = ''
  canRetryLoad.value = false

  try {
    const result = await generatorsApi.list()
    generators.value = Array.isArray(result) ? result : []
  } catch (error) {
    errorMessage.value = error.message || 'Не удалось загрузить генераторы.'
    canRetryLoad.value = true
  } finally {
    loading.value = false
  }
}

async function copyGenerator(generator) {
  if (actionInProgress.value) {
    return
  }

  actionInProgress.value = `copy-${generator.id}`
  errorMessage.value = ''
  successMessage.value = ''

  try {
    const copied = await generatorsApi.copy(generator.id)

    await router.push({
      name: 'generator-edit',
      params: { id: copied.id }
    })
  } catch (error) {
    errorMessage.value = error.message || 'Не удалось скопировать генератор.'
    canRetryLoad.value = false
  } finally {
    actionInProgress.value = null
  }
}

async function deleteGenerator(generator) {
  if (actionInProgress.value) {
    return
  }

  const confirmed = window.confirm(
    `Удалить генератор «${generator.name}»?\n\nОн исчезнет из списка.`
  )

  if (!confirmed) {
    return
  }

  actionInProgress.value = `delete-${generator.id}`
  errorMessage.value = ''
  successMessage.value = ''

  try {
    await generatorsApi.delete(generator.id)

    generators.value = generators.value.filter((item) => item.id !== generator.id)

    successMessage.value = `Генератор «${generator.name}» удалён.`
  } catch (error) {
    errorMessage.value = error.message || 'Не удалось удалить генератор.'
    canRetryLoad.value = false
  } finally {
    actionInProgress.value = null
  }
}

function dismissError() {
  errorMessage.value = ''
  canRetryLoad.value = false
}

function openCreateGenerator() {
  router.push({ name: 'generator-create' })
}

function openEditGenerator(generator) {
  router.push({
    name: 'generator-edit',
    params: { id: generator.id }
  })
}

function openViewGenerator(generator) {
  router.push({
    name: 'generator-view',
    params: { id: generator.id }
  })
}

onMounted(async () => {
  await loadViewPreference()
  await loadGenerators()
})
</script>

<template>
  <section class="flex h-full min-h-0 flex-col gap-6">
    <!-- Заголовок страницы -->
    <div class="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
      <div>
        <h1 class="text-2xl font-semibold text-default">Мои генераторы</h1>

        <p class="mt-1 text-sm text-description">Управление генераторами случайных данных.</p>

        <B24Button color="air-primary" @click="openCreateGenerator"> Создать генератор </B24Button>
      </div>
    </div>

    <!-- Панель инструментов -->
    <div class="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
      <div class="text-sm text-description">Всего генераторов: {{ generators.length }}</div>

      <div class="flex items-center gap-2">
        <span class="mr-1 text-sm text-description"> Вид: </span>

        <B24Button
          size="sm"
          :color="viewMode === 'table' ? 'air-primary' : 'air-secondary-no-accent'"
          @click="changeView('table')"
        >
          Таблица
        </B24Button>

        <B24Button
          size="sm"
          :color="viewMode === 'cards' ? 'air-primary' : 'air-secondary-no-accent'"
          @click="changeView('cards')"
        >
          Карточки
        </B24Button>

        <B24Button
          size="sm"
          color="air-secondary-no-accent"
          :loading="loading"
          :disabled="loading || Boolean(actionInProgress)"
          @click="loadGenerators"
        >
          Обновить
        </B24Button>
      </div>
    </div>

    <!-- Сообщение об ошибке -->
    <B24Card v-if="errorMessage" class="border border-(--ui-color-accent-main-alert)">
      <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p class="font-medium text-default">Не удалось выполнить операцию</p>

          <p class="mt-1 text-sm text-description">
            {{ errorMessage }}
          </p>
        </div>

        <B24Button
          v-if="canRetryLoad"
          size="sm"
          color="air-secondary-no-accent"
          :loading="loading"
          :disabled="loading"
          @click="loadGenerators"
        >
          Повторить
        </B24Button>

        <B24Button v-else size="sm" color="air-secondary-no-accent" @click="dismissError">
          Закрыть
        </B24Button>
      </div>
    </B24Card>

    <!-- Успешное действие -->
    <B24Card v-if="successMessage" class="border border-(--ui-color-accent-main-success)">
      <p class="text-sm text-default">
        {{ successMessage }}
      </p>
    </B24Card>

    <div class="min-h-0 flex-1 overflow-y-auto">
      <!-- Загрузка -->
      <B24Card v-if="loading">
        <div class="flex items-center justify-center gap-3 py-12">
          <div
            class="h-6 w-6 animate-spin rounded-full border-2 border-current border-r-transparent"
          />

          <span class="text-sm text-description"> Загружаем генераторы... </span>
        </div>
      </B24Card>

      <!-- Пустой список -->
      <B24Card v-else-if="isEmpty">
        <div class="flex flex-col items-center px-4 py-12 text-center">
          <div
            class="mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-elevated text-2xl"
          >
            ⚙
          </div>

          <h2 class="text-lg font-semibold text-default">Пока нет генераторов</h2>

          <p class="mt-2 max-w-md text-sm text-description">
            Здесь будут отображаться генераторы случайных чисел и текста, созданные в вашем портале
            Bitrix24.
          </p>

          <p class="mt-4 text-xs text-description">
            Нажмите «Создать генератор», чтобы перейти к настройке нового генератора. Форма создания
            будет реализована на следующем этапе разработки.
          </p>
        </div>
      </B24Card>

      <!-- Табличное представление -->
      <B24Card v-else-if="!loading && viewMode === 'table' && generators.length">
        <div class="overflow-x-auto">
          <table class="w-full min-w-[720px] text-sm">
            <thead>
              <tr class="border-b border-muted text-left text-description">
                <th class="px-4 py-3 font-medium">Название</th>

                <th class="px-4 py-3 font-medium">Тип</th>

                <th class="px-4 py-3 font-medium">Параметры</th>

                <th class="px-4 py-3 font-medium">Дата создания</th>

                <th class="px-4 py-3 text-right font-medium">Действия</th>
              </tr>
            </thead>

            <tbody>
              <tr
                v-for="generator in generators"
                :key="generator.id"
                class="border-b border-muted last:border-0 hover:bg-elevated"
              >
                <td class="px-4 py-4 font-medium">
                  <button
                    type="button"
                    class="cursor-pointer text-default underline-offset-4 hover:underline focus-visible:underline"
                    @click="openViewGenerator(generator)"
                  >
                    {{ generator.name }}
                  </button>
                </td>

                <td class="px-4 py-4">
                  <span class="inline-flex rounded-md bg-elevated px-2 py-1 text-xs text-default">
                    {{ getTypeLabel(generator.type) }}
                  </span>
                </td>

                <td class="px-4 py-4 text-description">
                  {{ getConfigDescription(generator) }}
                </td>

                <td class="px-4 py-4 whitespace-nowrap text-description">
                  {{ formatDate(generator.created_at) }}
                </td>

                <td class="px-4 py-4">
                  <div class="flex justify-end gap-1">
                    <B24Button
                      size="xs"
                      color="air-secondary-no-accent"
                      :disabled="Boolean(actionInProgress)"
                      @click="openEditGenerator(generator)"
                    >
                      Изменить
                    </B24Button>

                    <B24Button
                      size="xs"
                      color="air-secondary-no-accent"
                      :loading="actionInProgress === `copy-${generator.id}`"
                      :disabled="Boolean(actionInProgress)"
                      @click="copyGenerator(generator)"
                    >
                      Копировать
                    </B24Button>

                    <B24Button
                      size="xs"
                      color="air-secondary-alert"
                      :loading="actionInProgress === `delete-${generator.id}`"
                      :disabled="Boolean(actionInProgress)"
                      @click="deleteGenerator(generator)"
                    >
                      Удалить
                    </B24Button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </B24Card>

      <!-- Представление карточками -->
      <div
        v-else-if="!loading && viewMode === 'cards' && generators.length"
        class="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3"
      >
        <B24Card v-for="generator in generators" :key="generator.id" class="flex flex-col">
          <div class="flex-1">
            <div class="flex items-start justify-between gap-3">
              <h2 class="text-base font-semibold">
                <button
                  type="button"
                  class="cursor-pointer text-default text-left underline-offset-4 hover:underline focus-visible:underline"
                  @click="openViewGenerator(generator)"
                >
                  {{ generator.name }}
                </button>
              </h2>

              <span class="shrink-0 rounded-md bg-elevated px-2 py-1 text-xs text-description">
                {{ getTypeLabel(generator.type) }}
              </span>
            </div>

            <div class="mt-4 space-y-2 text-sm">
              <div>
                <span class="text-description"> Параметры: </span>

                <span class="ml-1 text-default">
                  {{ getConfigDescription(generator) }}
                </span>
              </div>

              <div>
                <span class="text-description"> Создан: </span>

                <span class="ml-1 text-default">
                  {{ formatDate(generator.created_at) }}
                </span>
              </div>
            </div>
          </div>

          <div class="mt-5 flex flex-wrap gap-2 border-t border-muted pt-4">
            <B24Button
              size="xs"
              color="air-secondary-no-accent"
              :disabled="Boolean(actionInProgress)"
              @click="openEditGenerator(generator)"
            >
              Изменить
            </B24Button>

            <B24Button
              size="sm"
              color="air-secondary-no-accent"
              :loading="actionInProgress === `copy-${generator.id}`"
              :disabled="Boolean(actionInProgress)"
              @click="copyGenerator(generator)"
            >
              Копировать
            </B24Button>

            <B24Button
              size="sm"
              color="air-secondary-alert"
              :loading="actionInProgress === `delete-${generator.id}`"
              :disabled="Boolean(actionInProgress)"
              @click="deleteGenerator(generator)"
            >
              Удалить
            </B24Button>
          </div>
        </B24Card>
      </div>
    </div>
  </section>
</template>
