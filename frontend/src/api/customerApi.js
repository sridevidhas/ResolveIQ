import api from './axiosInstance';

const data = (r) => r.data;
export const listCustomers = (params) => api.get('/customers/', { params }).then(data);
export const getCustomer = (id) => api.get(`/customers/${id}/`).then(data);
export const createCustomer = (body) => api.post('/customers/', body).then(data);
export const updateCustomer = (id, body) => api.patch(`/customers/${id}/`, body).then(data);
export const getCustomer360 = (id) => api.get(`/customers/${id}/360/`).then(data);
