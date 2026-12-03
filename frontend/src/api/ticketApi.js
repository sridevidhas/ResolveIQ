import api from './axiosInstance';

const data = (r) => r.data;
export const listTickets = (params) => api.get('/tickets/', { params }).then(data);
export const getTicket = (id) => api.get(`/tickets/${id}/`).then(data);
export const createTicket = (body) => api.post('/tickets/', body).then(data);
export const updateTicket = (id, body) => api.patch(`/tickets/${id}/`, body).then(data);
export const setStatus = (id, status, resolution = '') => api.post(`/tickets/${id}/set_status/`, { status, resolution }).then(data);
export const assignTicket = (id, assignee) => api.post(`/tickets/${id}/assign/`, { assignee }).then(data);
export const overridePriority = (id, priority, reason) => api.post(`/tickets/${id}/override_priority/`, { priority, reason }).then(data);
export const addNote = (id, text) => api.post(`/tickets/${id}/notes/`, { text }).then(data);
export const reopenTicket = (id, reason) => api.post(`/tickets/${id}/reopen/`, { reason }).then(data);
export const getHistory = (id) => api.get(`/tickets/${id}/history/`).then(data);
export const getInsights = (id) => api.get(`/tickets/${id}/insights/`).then(data);
export const recommendAgent = (id) => api.get(`/tickets/${id}/recommend_agent/`).then(data);
