import api from './api';

export const dashboardService = {
  async getStats() {
    const { data } = await api.get('/api/dashboard/stats');
    return data;
  },
};
