import api from './axiosInstance';

const data = (r) => r.data;
export const askCopilot = (question) => api.post('/assistant/ask/', { question }, { timeout: 60000 }).then(data);
export const copilotStatus = () => api.get('/assistant/status/').then(data);
export const globalSearch = (q) => api.get('/search/', { params: { q } }).then(data);
