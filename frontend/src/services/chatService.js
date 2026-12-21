import api from './api';

export const chatService = {
  async sendMessage({
    question,
    sessionId = null,
    topK = undefined,
    similarityThreshold = undefined,
    useHybrid = undefined,
    fileType = undefined,
  }) {
    const payload = { question };
    if (sessionId !== null && sessionId !== undefined) payload.session_id = sessionId;
    if (topK !== undefined) payload.top_k = topK;
    if (similarityThreshold !== undefined) payload.similarity_threshold = similarityThreshold;
    if (useHybrid !== undefined) payload.use_hybrid = useHybrid;
    if (fileType) payload.file_type = fileType;

    const { data } = await api.post('/api/chat', payload, { timeout: 90000 });
    return data;
  },

  async getSessions() {
    const { data } = await api.get('/api/chat/sessions');
    return data;
  },

  async getHistory(sessionId) {
    const params = sessionId ? { session_id: sessionId } : {};
    const { data } = await api.get('/api/chat/history', { params });
    return data;
  },

  async deleteSession(sessionId) {
    const { data } = await api.delete(`/api/chat/sessions/${sessionId}`);
    return data;
  },
};
