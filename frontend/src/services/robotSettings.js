import { apiRequest } from './api'

export const robotSettingsApi = {
  listDealFields() {
    return apiRequest('/api/robot-settings/deal-fields')
  }
}
