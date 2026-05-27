import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { jwtDecode } from 'jwt-decode';

interface AuthContextType {
  token: string | null;
  username: string | null;
  isAuthenticated: boolean;
  login: (form: FormData) => Promise<boolean>;
  logout: () => void;
  secureFetch: (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('inqaz_token'));
  const [refreshToken, setRefreshToken] = useState<string | null>(() => localStorage.getItem('inqaz_refresh_token'));
  const [username, setUsername] = useState<string | null>(null);

  useEffect(() => {
    if (token) {
      try {
        const decoded: any = jwtDecode(token);
        setUsername(decoded.sub || 'Operator');
      } catch (_) {
        logout();
      }
    }
  }, [token]);

  const logout = useCallback(() => {
    setToken(null);
    setRefreshToken(null);
    setUsername(null);
    localStorage.removeItem('inqaz_token');
    localStorage.removeItem('inqaz_refresh_token');
  }, []);

  const login = async (form: FormData): Promise<boolean> => {
    try {
      const response = await fetch('/api/v1/auth/login', {
        method: 'POST',
        body: form,
      });

      if (response.ok) {
        const data = await response.json();
        setToken(data.access_token);
        setRefreshToken(data.refresh_token);
        localStorage.setItem('inqaz_token', data.access_token);
        localStorage.setItem('inqaz_refresh_token', data.refresh_token);
        return true;
      }
    } catch (e) {
      console.error('[AuthContext] Login request failed:', e);
    }
    return false;
  };

  const doTokenRefresh = async (currRefresh: string): Promise<string | null> => {
    try {
      const response = await fetch('/api/v1/auth/refresh', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: currRefresh }),
      });

      if (response.ok) {
        const data = await response.json();
        setToken(data.access_token);
        setRefreshToken(data.refresh_token);
        localStorage.setItem('inqaz_token', data.access_token);
        localStorage.setItem('inqaz_refresh_token', data.refresh_token);
        return data.access_token;
      }
    } catch (e) {
      console.error('[AuthContext] Session sliding refresh failed:', e);
    }
    logout();
    return null;
  };

  const secureFetch = async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    let activeToken = token;
    
    // Proactive sliding gate check: If token is within 30s of expiry, refresh it
    if (activeToken) {
      try {
        const decoded: any = jwtDecode(activeToken);
        const expTime = decoded.exp * 1000;
        const now = Date.now();
        if (expTime - now < 30000) {
          if (refreshToken) {
            console.log('[AuthContext] Proactively refreshing access token...');
            const newToken = await doTokenRefresh(refreshToken);
            if (newToken) activeToken = newToken;
          }
        }
      } catch (_) {}
    }

    const headers = new Headers(init?.headers || {});
    if (activeToken) {
      headers.set('Authorization', `Bearer ${activeToken}`);
    }

    const newInit = { ...init, headers };
    let response = await fetch(input, newInit);

    // Reactive sliding gate check: If backend returns 401, refresh token and retry original call
    if (response.status === 401 && refreshToken) {
      console.log('[AuthContext] Access expired (401). Reactively refreshing session...');
      const newToken = await doTokenRefresh(refreshToken);
      if (newToken) {
        headers.set('Authorization', `Bearer ${newToken}`);
        response = await fetch(input, { ...init, headers });
      }
    }

    return response;
  };

  return (
    <AuthContext.Provider
      value={{
        token,
        username,
        isAuthenticated: !!token,
        login,
        logout,
        secureFetch,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used within an AuthProvider');
  return context;
};
