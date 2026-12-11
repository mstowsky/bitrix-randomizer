import { createRouter, createWebHashHistory } from 'vue-router'

import GeneratorsView from '../views/GeneratorsView.vue'

import GeneratorFormPlaceholderView from '../views/GeneratorFormView.vue'
import GeneratorViewView from '../views/GeneratorViewView.vue'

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
  },
  {
    path: '/generators/:id/view',
    name: 'generator-view',
    component: GeneratorViewView
  }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

export default router
