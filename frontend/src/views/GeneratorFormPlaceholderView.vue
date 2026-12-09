<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()

const isEdit = computed(() => route.name === 'generator-edit')
</script>

<template>
  <section class="space-y-6">
    <div>
      <h1 class="text-2xl font-semibold text-default">
        {{ isEdit ? 'Редактирование генератора' : 'Создание генератора' }}
      </h1>

      <p class="mt-1 text-sm text-description">
        {{ isEdit
          ? 'Изменение параметров существующего генератора.'
          : 'Настройка нового генератора случайных данных.'
        }}
      </p>
    </div>

    <B24Card>
      <div class="flex flex-col items-center px-4 py-12 text-center">
        <h2 class="text-lg font-semibold text-default">
          Форма пока не реализована
        </h2>

        <p class="mt-2 max-w-md text-sm text-description">
          Интерфейс {{ isEdit ? 'редактирования' : 'создания' }}
          генераторов будет реализован в рамках этапа 07.04.
        </p>

        <B24Button
          class="mt-6"
          color="air-primary"
          @click="router.push({ name: 'generators' })"
        >
          Вернуться к списку
        </B24Button>
      </div>
    </B24Card>
  </section>
</template>
