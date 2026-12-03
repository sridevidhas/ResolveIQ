import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import * as authApi from '../api/authApi';
import { tokens } from '../api/axiosInstance';

const AuthContext = createContext(null);
const readStoredUser = () => {
  try { return JSON.parse(sessionStorage.getItem('riq_user') || 'null'); } catch { return null; }
};

export function AuthProvider({ children }) {
  const [user, setUser] = useState(readStoredUser);
  // If a token exists, confirm with the server that it is still valid before showing the app.
  const [checking, setChecking] = useState(Boolean(tokens.access));

  useEffect(() => {
    if (!tokens.access) return;
    authApi.me()
      .then((u) => { setUser(u); sessionStorage.setItem('riq_user', JSON.stringify(u)); })
      .catch(() => { tokens.clear(); setUser(null); })
      .finally(() => setChecking(false));
  }, []);

  // axiosInstance fires this when a refresh fails (session expired).
  useEffect(() => {
    const onLogout = () => setUser(null);
    window.addEventListener('riq:logout', onLogout);
    return () => window.removeEventListener('riq:logout', onLogout);
  }, []);

  const login = useCallback(async (email, password) => {
    const data = await authApi.login(email, password);
    tokens.set({ access: data.access, refresh: data.refresh });
    sessionStorage.setItem('riq_user', JSON.stringify(data.user));
    setUser(data.user);
    return data.user;
  }, []);

  const logout = useCallback(() => {
    tokens.clear();
    setUser(null);
  }, []);

  const value = useMemo(() => ({
    user, checking, login, logout,
    isManager: user?.role === 'admin' || user?.role === 'manager',
    isAdmin: user?.role === 'admin',
  }), [user, checking, login, logout]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
