<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { generatorsApi } from '../services/generators'

const route = useRoute()
const router = useRouter()

const generatorId = computed(() => route.params.id)

const generator = ref(null)
const loading = ref(true)
const errorMessage = ref('')
const actionInProgress = ref(null)

function getTypeLabel(type) {
  return type === 'number' ? 'Случайное число' : 'Случайный текст'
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

// Возвращаем фактически используемые группы символов.
function getEnabledCharacterGroups(config) {
  const groups = [
    { key: 'use_russian', label: 'Русские буквы' },
    { key: 'use_english', label: 'Английские буквы' },
    { key: 'use_digits', label: 'Цифры' },
    { key: 'use_special_chars', label: 'Специальные символы' }
  ]

  return groups.filter((group) => config[group.key])
}

// Возвращаем фактически используемый регистр букв.
function getEnabledCases(config) {
  const hasSelectedGroups =
    config.use_russian || config.use_english || config.use_digits || config.use_special_chars

  // Если группы не выбраны, используются все,
  // включая русские и английские буквы.
  const hasLetters = !hasSelectedGroups || config.use_russian || config.use_english

  if (!hasLetters) {
    return []
  }

  const cases = [
    { key: 'use_uppercase', label: 'Заглавные буквы' },
    { key: 'use_lowercase', label: 'Строчные буквы' }
  ]

  const selected = cases.filter((item) => config[item.key])

  // Если регистр не выбран, используются оба варианта.
  return selected.length > 0 ? selected : [{ key: 'both', label: 'Оба регистра' }]
}

async function loadGenerator() {
  loading.value = true
  errorMessage.value = ''

  try {
    generator.value = await generatorsApi.get(generatorId.value)
  } catch (error) {
    errorMessage.value = error.message || 'Не удалось загрузить генератор.'
  } finally {
    loading.value = false
  }
}

function goBack() {
  router.push({ name: 'generators' })
}

function openEditGenerator() {
  router.push({
    name: 'generator-edit',
    params: { id: generator.value.id },
    query: { returnTo: 'generator-view' }
  })
}

async function copyGenerator() {
  if (actionInProgress.value || !generator.value) {
    return
  }

  actionInProgress.value = 'copy'
  errorMessage.value = ''

  try {
    const copied = await generatorsApi.copy(generator.value.id)

    await router.push({
      name: 'generator-edit',
      params: { id: copied.id }
    })
  } catch (error) {
    errorMessage.value = error.message || 'Не удалось скопировать генератор.'
  } finally {
    actionInProgress.value = null
  }
}

async function deleteGenerator() {
  if (actionInProgress.value || !generator.value) {
    return
  }

  const confirmed = window.confirm(
    `Удалить генератор «${generator.value.name}»?\n\nОн исчезнет из списка.`
  )

  if (!confirmed) {
    return
  }

  actionInProgress.value = 'delete'
  errorMessage.value = ''

  try {
    await generatorsApi.delete(generator.value.id)

    await router.push({ name: 'generators' })
  } catch (error) {
    errorMessage.value = error.message || 'Не удалось удалить генератор.'
  } finally {
    actionInProgress.value = null
  }
}

onMounted(loadGenerator)
</script>

<template>
  <section class="flex h-full min-h-0 flex-col gap-6">
    <!-- Заголовок страницы -->
    <div>
      <h1 class="text-2xl font-semibold text-default">Просмотр генератора</h1>

      <p class="mt-1 text-sm text-description">
        Настройки сохранённого генератора. Режим просмотра.
      </p>
    </div>

    <!-- Прокручиваемая область -->
    <div class="min-h-0 flex-1 overflow-y-auto pb-2">
      <!-- Загрузка -->
      <B24Card v-if="loading">
        <div class="flex items-center justify-center gap-3 py-12">
          <div
            class="h-6 w-6 animate-spin rounded-full border-2 border-current border-r-transparent"
          />

          <span class="text-sm text-description"> Загружаем генератор... </span>
        </div>
      </B24Card>

      <!-- Ошибка -->
      <B24Card v-else-if="errorMessage" class="border border-(--ui-color-accent-main-alert)">
        <p class="text-sm text-default">
          {{ errorMessage }}
        </p>

        <div class="mt-4">
          <B24Button color="air-secondary-no-accent" @click="goBack">
            К списку генераторов
          </B24Button>
        </div>
      </B24Card>

      <!-- Информация о генераторе -->
      <B24Card v-else-if="generator">
        <div class="space-y-6">
          <!-- Основная информация -->
          <div class="space-y-4">
            <div class="space-y-1">
              <p class="text-sm text-description">Название генератора</p>

              <p class="font-medium text-default">
                {{ generator.name }}
              </p>
            </div>

            <div class="space-y-1">
              <p class="text-sm text-description">Тип генератора</p>

              <p class="text-default">
                {{ getTypeLabel(generator.type) }}
              </p>
            </div>

            <div class="space-y-1">
              <p class="text-sm text-description">Дата создания</p>

              <p class="text-default">
                {{ formatDate(generator.created_at) }}
              </p>
            </div>
          </div>

          <div class="border-t border-muted pt-5 space-y-5">
            <h2 class="text-base font-semibold text-default">Параметры генерации</h2>

            <!-- Параметры числового генератора -->
            <template v-if="generator.type === 'number'">
              <div class="space-y-1">
                <p class="text-sm text-description">Минимальное значение</p>

                <p class="text-default">
                  {{ generator.config.min_value }}
                </p>
              </div>

              <div class="space-y-1">
                <p class="text-sm text-description">Максимальное значение</p>

                <p class="text-default">
                  {{ generator.config.max_value }}
                </p>
              </div>
            </template>

            <!-- Параметры текстового генератора -->
            <template v-else-if="generator.type === 'text'">
              <div class="space-y-1">
                <p class="text-sm text-description">Длина текста</p>

                <p class="text-default">{{ generator.config.length }} символов</p>
              </div>

              <div class="space-y-2">
                <p class="text-sm text-description">Используемые группы символов</p>

                <p
                  v-if="getEnabledCharacterGroups(generator.config).length === 0"
                  class="text-default"
                >
                  Все символы
                </p>

                <ul v-else class="list-disc space-y-1 pl-5 text-default">
                  <li v-for="group in getEnabledCharacterGroups(generator.config)" :key="group.key">
                    {{ group.label }}
                  </li>
                </ul>
              </div>

              <div v-if="getEnabledCases(generator.config).length" class="space-y-2">
                <p class="text-sm text-description">Регистр букв</p>

                <p
                  v-if="getEnabledCases(generator.config).some((item) => item.key === 'both')"
                  class="text-default"
                >
                  Оба регистра
                </p>

                <ul v-else class="list-disc space-y-1 pl-5 text-default">
                  <li v-for="item in getEnabledCases(generator.config)" :key="item.key">
                    {{ item.label }}
                  </li>
                </ul>
              </div>
            </template>
          </div>

          <!-- Действия с генератором -->
          <div class="flex flex-wrap justify-end gap-2 border-t border-muted pt-5">
            <B24Button color="air-secondary-no-accent" @click="goBack">
              К списку генераторов
            </B24Button>

            <B24Button
              color="air-secondary-no-accent"
              :disabled="Boolean(actionInProgress)"
              @click="openEditGenerator"
            >
              Изменить
            </B24Button>

            <B24Button
              color="air-secondary-no-accent"
              :loading="actionInProgress === 'copy'"
              :disabled="Boolean(actionInProgress)"
              @click="copyGenerator"
            >
              Копировать
            </B24Button>

            <B24Button
              color="air-secondary-alert"
              :loading="actionInProgress === 'delete'"
              :disabled="Boolean(actionInProgress)"
              @click="deleteGenerator"
            >
              Удалить
            </B24Button>
          </div>
        </div>
      </B24Card>
    </div>
  </section>
</template>
