import { apiRequest } from './api'

export const generatorsApi = {
  list() {
    return apiRequest('/api/generators')
  },

  get(id) {
    return apiRequest(`/api/generators/${id}`)
  },

  create(data) {
    return apiRequest('/api/generators', {
      method: 'POST',
      body: data
    })
  },

  update(id, data) {
    return apiRequest(`/api/generators/${id}`, {
      method: 'PATCH',
      body: data
    })
  },

  copy(id) {
    return apiRequest(`/api/generators/${id}/copy`, {
      method: 'POST'
    })
  },

  delete(id) {
    return apiRequest(`/api/generators/${id}`, {
      method: 'DELETE'
    })
  },

  preview(data) {
    return apiRequest('/api/generators/preview', {
      method: 'POST',
      body: data
    })
  }
}
