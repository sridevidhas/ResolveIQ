import api, { API_URL } from './axiosInstance';
import axios from 'axios';

// Login uses a bare axios call so a wrong password is not treated like an expired session.
export const login = (email, password) =>
  axios.post(`${API_URL}/auth/login/`, { username: email, password }).then((r) => r.data);
export const me = () => api.get('/auth/me/').then((r) => r.data);
export const listAgents = () => api.get('/users/agents/').then((r) => r.data);

// Admin only
export const listUsers = (params) => api.get('/users/', { params }).then((r) => r.data);
export const createUser = (data) => api.post('/users/', data).then((r) => r.data);
export const updateUser = (id, data) => api.patch(`/users/${id}/`, data).then((r) => r.data);
export const listSlaPolicies = () => api.get('/sla-policies/').then((r) => r.data);
export const createSlaPolicy = (data) => api.post('/sla-policies/', data).then((r) => r.data);
export const updateSlaPolicy = (id, data) => api.patch(`/sla-policies/${id}/`, data).then((r) => r.data);
