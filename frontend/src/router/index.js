import { createRouter, createWebHashHistory } from 'vue-router'

import GeneratorsView from '../views/GeneratorsView.vue'

import GeneratorFormPlaceholderView from '../views/GeneratorFormPlaceholderView.vue'

const routes = [
  {
    path: '/',
    name: 'generators',
    component: GeneratorsView
  },
  {
    path: '/generators/new',
    name: 'generator-create',
    component: GeneratorFormPlaceholderView
  },
  {
    path: '/generators/:id/edit',
    name: 'generator-edit',
    component: GeneratorFormPlaceholderView
  }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

export default router
