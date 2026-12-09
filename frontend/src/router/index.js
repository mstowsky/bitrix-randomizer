import { createRouter, createWebHistory } from 'vue-router'

import GeneratorsView from '../views/GeneratorsView.vue'

const routes = [
  {
    path: '/',
    name: 'generators',
    component: GeneratorsView
  }
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes
})

export default router