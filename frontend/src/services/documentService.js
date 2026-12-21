import api from './api';

export const documentService = {
  async list() {
    const { data } = await api.get('/api/documents');
    return data;
  },

  async get(id) {
    const { data } = await api.get(`/api/documents/${id}`);
    return data;
  },

  async getChunks(id) {
    const { data } = await api.get(`/api/documents/${id}/chunks`);
    return data;
  },

  async upload(file, onProgress) {
    const formData = new FormData();
    formData.append('file', file);
    const { data } = await api.post('/api/documents/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 120000,
      onUploadProgress: (progressEvent) => {
        if (onProgress && progressEvent.total) {
          const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
          onProgress(percent);
        }
      },
    });
    return data;
  },

  async remove(id) {
    const { data } = await api.delete(`/api/documents/${id}`);
    return data;
  },
};
