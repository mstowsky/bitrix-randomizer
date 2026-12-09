import { createRouter, createWebHashHistory } from 'vue-router'

import GeneratorsView from '../views/GeneratorsView.vue'

const routes = [
  {
    path: '/',
    name: 'generators',
    component: GeneratorsView
  }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

export default router