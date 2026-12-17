<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { generatorsApi } from '../services/generators'

const route = useRoute()
const router = useRouter()

const previewLoading = ref(false)
const previewResult = ref(null)
const previewErrorMessage = ref('')

// Определяем режим работы формы.
const isEdit = computed(() => route.name === 'generator-edit')
const generatorId = computed(() => route.params.id)

// Состояние формы.
const form = reactive({
  name: '',
  type: 'number',

  // Настройки числового генератора.
  min_value: -10,
  max_value: 10,

  // Настройки текстового генератора.
  length: 10,
  use_russian: false,
  use_english: false,
  use_digits: false,
  use_special_chars: false,
  use_uppercase: false,
  use_lowercase: false,
  allow_spaces: false
})

const loading = ref(false)
const saving = ref(false)
const errorMessage = ref('')

// Конфигурация для числового генератора.
function getNumberConfig() {
  return {
    min_value: Number(form.min_value),
    max_value: Number(form.max_value)
  }
}

// Конфигурация для текстового генератора.
function getTextConfig() {
  return {
    length: Number(form.length),
    use_russian: form.use_russian,
    use_english: form.use_english,
    use_digits: form.use_digits,
    use_special_chars: form.use_special_chars,
    use_uppercase: form.use_uppercase,
    use_lowercase: form.use_lowercase,
    allow_spaces: form.allow_spaces
  }
}

// Собираем конфигурацию выбранного типа.
function getConfig() {
  return form.type === 'number' ? getNumberConfig() : getTextConfig()
}

// Проверяем параметры генерации до отправки на сервер.
function validateConfig() {
  if (form.type === 'number') {
    if (
      form.min_value === '' ||
      form.max_value === '' ||
      !Number.isSafeInteger(Number(form.min_value)) ||
      !Number.isSafeInteger(Number(form.max_value))
    ) {
      return 'Введите целые числовые значения в допустимом диапазоне.'
    }

    if (Number(form.min_value) > Number(form.max_value)) {
      return 'Минимальное значение не может превышать максимальное.'
    }
  }

  if (form.type === 'text') {
    if (!Number.isInteger(Number(form.length)) || Number(form.length) < 1) {
      return 'Длина текста должна быть положительным целым числом.'
    }

    if (Number(form.length) > 2048) {
      return 'Максимальная длина текста — 2048 символов.'
    }
  }

  return ''
}

/// Проверяем всю форму перед сохранением.
function validateForm() {
  if (!form.name.trim()) {
    return 'Введите название генератора.'
  }

  if (form.name.trim().length > 255) {
    return 'Название не должно превышать 255 символов.'
  }

  return validateConfig()
}

// Выполняем тестовую генерацию без сохранения генератора.
async function previewGenerator() {
  if (previewLoading.value || saving.value || loading.value) {
    return
  }

  previewErrorMessage.value = validateConfig()
  previewResult.value = null

  if (previewErrorMessage.value) {
    return
  }

  previewLoading.value = true

  try {
    const response = await generatorsApi.preview({
      type: form.type,
      config: getConfig()
    })

    previewResult.value = response.result
  } catch (error) {
    previewErrorMessage.value = error.message || 'Не удалось выполнить тестовую генерацию.'
  } finally {
    previewLoading.value = false
  }
}

// Сбрасываем предыдущий результат при изменении настроек.
watch(
  () => [
    form.type,
    form.min_value,
    form.max_value,
    form.length,
    form.use_russian,
    form.use_english,
    form.use_digits,
    form.use_special_chars,
    form.use_uppercase,
    form.use_lowercase,
    form.allow_spaces
  ],
  () => {
    previewResult.value = null
    previewErrorMessage.value = ''
  }
)

// Заполняем форму полученными с сервера данными.
function populateForm(generator) {
  form.name = generator.name
  form.type = generator.type

  if (generator.type === 'number') {
    form.min_value = generator.config.min_value
    form.max_value = generator.config.max_value
  } else {
    form.length = generator.config.length
    form.use_russian = generator.config.use_russian
    form.use_english = generator.config.use_english
    form.use_digits = generator.config.use_digits
    form.use_special_chars = generator.config.use_special_chars
    form.use_uppercase = generator.config.use_uppercase
    form.use_lowercase = generator.config.use_lowercase
    form.allow_spaces = generator.config.allow_spaces ?? false
  }
}

// Загружаем существующий генератор при редактировании.
async function loadGenerator() {
  if (!isEdit.value) {
    return
  }

  loading.value = true
  errorMessage.value = ''

  try {
    const generator = await generatorsApi.get(generatorId.value)
    populateForm(generator)
  } catch (error) {
    errorMessage.value = error.message || 'Не удалось загрузить генератор.'
  } finally {
    loading.value = false
  }
}

// Сохраняем новый или изменённый генератор.
async function saveGenerator() {
  if (saving.value || loading.value) {
    return
  }

  errorMessage.value = validateForm()

  if (errorMessage.value) {
    return
  }

  saving.value = true

  try {
    if (isEdit.value) {
      await generatorsApi.update(generatorId.value, {
        name: form.name.trim(),
        config: getConfig()
      })
    } else {
      await generatorsApi.create({
        name: form.name.trim(),
        type: form.type,
        config: getConfig()
      })
    }

    if (route.query.returnTo === 'generator-view' && isEdit.value) {
      await router.push({
        name: 'generator-view',
        params: { id: generatorId.value }
      })
    } else {
      await router.push({ name: 'generators' })
    }
  } catch (error) {
    errorMessage.value = error.message || 'Не удалось сохранить генератор.'
  } finally {
    saving.value = false
  }
}

// Возвращаемся к списку генераторов.
function cancel() {
  if (route.query.returnTo === 'generator-view' && isEdit.value) {
    router.push({
      name: 'generator-view',
      params: { id: generatorId.value }
    })
  } else {
    router.push({ name: 'generators' })
  }
}

onMounted(loadGenerator)
</script>

<template>
  <section class="flex h-full min-h-0 flex-col gap-6">
    <!-- Заголовок страницы -->
    <div>
      <h1 class="text-2xl font-semibold text-default">
        {{ isEdit ? 'Редактирование генератора' : 'Создание генератора' }}
      </h1>

      <p class="mt-1 text-sm text-description">
        {{
          isEdit
            ? 'Изменение параметров существующего генератора.'
            : 'Настройка нового генератора случайных данных.'
        }}
      </p>
    </div>

    <!-- Прокручиваемая область формы -->
    <div class="min-h-0 flex-1 overflow-y-auto pb-2">
      <!-- Загрузка данных -->
      <B24Card v-if="loading">
        <div class="flex items-center justify-center gap-3 py-12">
          <div
            class="h-6 w-6 animate-spin rounded-full border-2 border-current border-r-transparent"
          />

          <span class="text-sm text-description">Загружаем генератор...</span>
        </div>
      </B24Card>

      <template v-else>
        <!-- Ошибка -->
        <B24Card v-if="errorMessage" class="border border-(--ui-color-accent-main-alert)">
          <p class="text-sm text-default">
            {{ errorMessage }}
          </p>
        </B24Card>

        <!-- Основная форма -->
        <B24Card>
          <form class="space-y-6" @submit.prevent="saveGenerator">
            <!-- Название -->
            <div class="space-y-2">
              <label for="generator-name" class="block text-sm font-medium text-default">
                Название генератора
              </label>

              <input
                id="generator-name"
                v-model="form.name"
                type="text"
                maxlength="255"
                required
                placeholder="Например, Случайное число"
                class="w-full rounded-lg border border-muted bg-transparent px-3 py-2 text-sm text-default outline-none focus:border-(--ui-color-accent-main-primary)"
              />
            </div>

            <!-- Тип генератора -->
            <div class="space-y-2">
              <label for="generator-type" class="block text-sm font-medium text-default">
                Тип генератора
              </label>

              <select
                id="generator-type"
                v-model="form.type"
                :disabled="isEdit"
                class="w-[30ch] max-w-full rounded-lg border border-muted bg-transparent px-3 py-2 text-sm text-default outline-none focus:border-(--ui-color-accent-main-primary) disabled:cursor-not-allowed disabled:opacity-60"
              >
                <option value="number">Случайное число</option>
                <option value="text">Случайный текст</option>
              </select>

              <p v-if="form.type === 'number'" class="text-xs text-description">
                Генератор создаёт случайное целое число, включая граничные значения.
              </p>

              <p v-else class="text-xs text-description">
                Генератор создаёт случайный текст заданной длины из выбранных групп символов.
              </p>

              <p v-if="isEdit" class="text-xs text-description">
                Тип существующего генератора изменить нельзя.
              </p>
            </div>

            <!-- Параметры числового генератора -->
            <div v-if="form.type === 'number'" class="space-y-4 border-t border-muted pt-5">
              <h2 class="text-base font-semibold text-default">Параметры генерации</h2>

              <div class="flex flex-col gap-4">
                <div class="space-y-2">
                  <label for="min-value" class="block text-sm font-medium text-default">
                    Минимальное значение
                  </label>

                  <input
                    id="min-value"
                    v-model.number="form.min_value"
                    type="number"
                    step="1"
                    required
                    class="w-[10ch] max-w-full rounded-lg border border-muted bg-transparent px-3 py-2 text-sm text-default outline-none focus:border-(--ui-color-accent-main-primary)"
                  />
                </div>

                <div class="space-y-2">
                  <label for="max-value" class="block text-sm font-medium text-default">
                    Максимальное значение
                  </label>

                  <input
                    id="max-value"
                    v-model.number="form.max_value"
                    type="number"
                    step="1"
                    required
                    class="w-[10ch] max-w-full rounded-lg border border-muted bg-transparent px-3 py-2 text-sm text-default outline-none focus:border-(--ui-color-accent-main-primary)"
                  />
                </div>
              </div>
            </div>

            <!-- Параметры текстового генератора -->
            <div v-if="form.type === 'text'" class="space-y-5 border-t border-muted pt-5">
              <h2 class="text-base font-semibold text-default">Параметры генерации</h2>

              <!-- Длина текста -->
              <div class="space-y-2">
                <label for="text-length" class="block text-sm font-medium text-default">
                  Длина текста
                </label>

                <input
                  id="text-length"
                  v-model.number="form.length"
                  type="number"
                  min="1"
                  max="2048"
                  step="1"
                  required
                  class="w-[10ch] max-w-full rounded-lg border border-muted bg-transparent px-3 py-2 text-sm text-default outline-none focus:border-(--ui-color-accent-main-primary)"
                />

                <p class="text-xs text-description">От 1 до 2048 символов.</p>
              </div>

              <!-- Настройки символов и регистра -->
              <div class="grid grid-cols-1 gap-6 sm:grid-cols-2">
                <!-- Набор символов -->
                <fieldset class="space-y-3">
                  <legend class="text-sm font-medium text-default">Набор символов</legend>

                  <div class="flex flex-col gap-3">
                    <label class="flex items-center gap-2 text-sm text-default">
                      <input
                        v-model="form.use_russian"
                        type="checkbox"
                        class="size-4 accent-current"
                      />
                      Русские буквы (А, Б, В)
                    </label>

                    <label class="flex items-center gap-2 text-sm text-default">
                      <input
                        v-model="form.use_english"
                        type="checkbox"
                        class="size-4 accent-current"
                      />
                      Английские буквы (A, B, C)
                    </label>

                    <label class="flex items-center gap-2 text-sm text-default">
                      <input
                        v-model="form.use_digits"
                        type="checkbox"
                        class="size-4 accent-current"
                      />
                      Цифры (1, 2, 3)
                    </label>

                    <label class="flex items-center gap-2 text-sm text-default">
                      <input
                        v-model="form.use_special_chars"
                        type="checkbox"
                        class="size-4 accent-current"
                      />
                      Специальные символы (!, ?, #)
                    </label>
                  </div>

                  <p class="text-xs text-description">
                    Если ничего не выбрано, будут использоваться все четыре группы символов.
                  </p>
                </fieldset>

                <!-- Регистр букв -->
                <fieldset class="space-y-3">
                  <legend class="text-sm font-medium text-default">Регистр букв</legend>

                  <div class="flex flex-col gap-3">
                    <label class="flex items-center gap-2 text-sm text-default">
                      <input
                        v-model="form.use_uppercase"
                        type="checkbox"
                        class="size-4 accent-current"
                      />
                      Заглавные буквы (А, Б, C)
                    </label>

                    <label class="flex items-center gap-2 text-sm text-default">
                      <input
                        v-model="form.use_lowercase"
                        type="checkbox"
                        class="size-4 accent-current"
                      />
                      Строчные буквы (а, б, c)
                    </label>
                  </div>

                  <p class="text-xs text-description">
                    Если ни один вариант не выбран, будут использоваться оба регистра.
                  </p>
                  <label class="mt-4 flex items-center gap-2 text-sm text-default">
                    <input
                      v-model="form.allow_spaces"
                      type="checkbox"
                      class="size-4 accent-current"
                    />
                    Разрешить пробелы
                  </label>
                </fieldset>
              </div>
            </div>

            <!-- Предварительная генерация -->
            <div class="space-y-4 border-t border-muted pt-5">
              <div>
                <h2 class="text-base font-semibold text-default">Тестовая генерация</h2>

                <p class="mt-1 text-sm text-description">
                  Проверьте работу генератора с текущими настройками. Результат не сохраняется.
                </p>
              </div>

              <B24Button
                type="button"
                color="air-secondary-no-accent"
                :loading="previewLoading"
                :disabled="previewLoading || saving"
                @click="previewGenerator"
              >
                Протестировать
              </B24Button>

              <!-- Результат генерации -->
              <div
                v-if="previewResult !== null"
                class="rounded-lg border border-muted bg-(--ui-color-background-secondary) p-4"
              >
                <p class="text-sm text-description">Результат генерации</p>

                <p class="mt-2 break-all font-mono text-lg font-semibold text-default">
                  {{ previewResult }}
                </p>
              </div>

              <!-- Ошибка генерации -->
              <div
                v-if="previewErrorMessage"
                class="rounded-lg border border-(--ui-color-accent-main-alert) p-4"
              >
                <p class="text-sm text-default">
                  {{ previewErrorMessage }}
                </p>
              </div>
            </div>

            <!-- Кнопки -->
            <div class="flex flex-wrap justify-end gap-3 border-t border-muted pt-5">
              <B24Button
                type="button"
                color="air-secondary-no-accent"
                :disabled="saving"
                @click="cancel"
              >
                Отмена
              </B24Button>

              <B24Button type="submit" color="air-primary" :loading="saving" :disabled="saving">
                {{ saving ? 'Сохранение...' : 'Сохранить' }}
              </B24Button>
            </div>
          </form>
        </B24Card>
      </template>
    </div>
  </section>
</template>
