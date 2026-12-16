<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()

const isRobotSettings = computed(() => route.name === 'robot-settings')
const showHeader = computed(() => !isRobotSettings.value)
</script>

<template>
  <div
    :class="
      isRobotSettings
        ? 'flex h-auto min-h-0 flex-col overflow-visible'
        : 'flex h-dvh min-h-0 flex-col overflow-hidden'
    "
  >
    <B24Header v-if="showHeader" title="Рандомайзер данных" />

    <B24Main
      :class="
        isRobotSettings
          ? 'flex-none overflow-visible'
          : 'min-h-0 flex-1 overflow-hidden'
      "
    >
      <div
        :class="
          isRobotSettings
            ? 'mx-auto flex h-auto w-full max-w-7xl flex-col px-4 py-0 sm:px-6 lg:px-8'
            : 'mx-auto flex h-full min-h-0 w-full max-w-7xl flex-col px-4 py-6 sm:px-6 lg:px-8'
        "
      >
        <div :class="isRobotSettings ? '' : 'min-h-0 flex-1'">
          <slot />
        </div>
      </div>
    </B24Main>
  </div>
</template>
