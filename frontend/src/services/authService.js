import api from './api';

export const authService = {
  async register({ email, password, fullName }) {
    const { data } = await api.post('/api/auth/register', {
      email,
      password,
      full_name: fullName,
    });
    return data;
  },

  async login({ email, password }) {
    const { data } = await api.post('/api/auth/login', { email, password });
    return data;
  },

  async me() {
    const { data } = await api.get('/api/auth/me');
    return data;
  },

  async updateProfile(fullName) {
    const { data } = await api.patch('/api/auth/me', { full_name: fullName });
    return data;
  },

  async changePassword(currentPassword, newPassword) {
    const { data } = await api.post('/api/auth/change-password', {
      current_password: currentPassword,
      new_password: newPassword,
    });
    return data;
  },

  async health() {
    const { data } = await api.get('/api/health');
    return data;
  },
};
