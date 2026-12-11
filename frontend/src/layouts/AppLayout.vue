<template>
  <div class="flex h-dvh min-h-0 flex-col overflow-hidden">
    <!-- Неподвижная шапка приложения -->
    <B24Header title="Рандомайзер данных" />

    <!-- Основная область занимает оставшуюся высоту -->
    <B24Main class="min-h-0 flex-1 overflow-hidden">
      <div class="mx-auto flex h-full min-h-0 w-full max-w-7xl flex-col px-4 py-6 sm:px-6 lg:px-8">
        <div class="min-h-0 flex-1">
          <slot />
        </div>
      </div>
    </B24Main>
  </div>
</template>
