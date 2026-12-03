import api from './axiosInstance';

const data = (r) => r.data;
export const listArticles = (params) => api.get('/knowledge/', { params }).then(data);
export const getArticle = (id) => api.get(`/knowledge/${id}/`).then(data);
export const createArticle = (body) => api.post('/knowledge/', body).then(data);
export const updateArticle = (id, body) => api.patch(`/knowledge/${id}/`, body).then(data);
export const deleteArticle = (id) => api.delete(`/knowledge/${id}/`);
