import api from './axiosInstance';

const data = (r) => r.data;
export const getDashboard = () => api.get('/dashboard/').then(data);
export const getBriefing = () => api.get('/briefing/').then(data);
export const getRiskRadar = () => api.get('/sla/risk-radar/').then(data);
export const getWorkload = () => api.get('/workload/').then(data);
export const getRecurringIssues = () => api.get('/recurring-issues/').then(data);
export const getDuplicates = () => api.get('/duplicates/').then(data);
export const getEscalations = () => api.get('/escalations/').then(data);
export const getReports = (days = 30) => api.get('/reports/', { params: { days } }).then(data);
export const getActivity = (params) => api.get('/activity/', { params }).then(data);
