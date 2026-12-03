import axios from 'axios';

// Base URL comes from the environment (frontend/.env), never hard-coded in components.
export const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api';

// Tokens live in sessionStorage: cleared when the tab closes, unlike localStorage.
// (Trade-off: any script running on the page could read them, so the app must never
// render untrusted HTML. A production system might prefer httpOnly cookies.)
export const tokens = {
  get access() { return sessionStorage.getItem('riq_access'); },
  get refresh() { return sessionStorage.getItem('riq_refresh'); },
  set({ access, refresh }) {
    if (access) sessionStorage.setItem('riq_access', access);
    if (refresh) sessionStorage.setItem('riq_refresh', refresh);
  },
  clear() {
    ['riq_access', 'riq_refresh', 'riq_user'].forEach((k) => sessionStorage.removeItem(k));
  },
};

const api = axios.create({ baseURL: API_URL, timeout: 20000 });

api.interceptors.request.use((config) => {
  if (tokens.access) config.headers.Authorization = `Bearer ${tokens.access}`;
  return config;
});

// One refresh at a time: concurrent 401s wait for the same refresh request.
let refreshing = null;
async function refreshAccessToken() {
  if (!tokens.refresh) throw new Error('no refresh token');
  if (!refreshing) {
    refreshing = axios
      .post(`${API_URL}/auth/refresh/`, { refresh: tokens.refresh })
      .then((res) => { tokens.set({ access: res.data.access }); return res.data.access; })
      .finally(() => { refreshing = null; });
  }
  return refreshing;
}

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    const isAuthCall = original?.url?.includes('/auth/login') || original?.url?.includes('/auth/refresh');
    if (error.response?.status === 401 && !original._retried && !isAuthCall) {
      original._retried = true;
      try {
        const access = await refreshAccessToken();
        original.headers.Authorization = `Bearer ${access}`;
        return api(original);
      } catch {
        tokens.clear();
        window.dispatchEvent(new Event('riq:logout'));   // AuthContext sends the user to /login
      }
    }
    return Promise.reject(error);
  },
);

export default api;
