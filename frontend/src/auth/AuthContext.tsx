import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { UserProfile, UserRole, LoginRequest, TokenResponse, DemoAccount } from '../types/auth';
import { authApi } from '../api/auth';

export const DEMO_ACCOUNTS: DemoAccount[] = [
  {
    username: 'admin_user',
    role: 'admin',
    title: 'System Administrator',
    description: 'Full unrestricted access across all mining intelligence modules & configuration',
    password: 'password123',
  },
  {
    username: 'geologist_user',
    role: 'geologist',
    title: 'Lead Exploration Geologist',
    description: 'Exploration prospectivity scoring, multi-modal feature vector inspection, satellite ingestion',
    password: 'password123',
  },
  {
    username: 'planner_user',
    role: 'planner',
    title: 'Senior Mine Planner',
    description: 'Production shortfall forecasting, What-If sandbox simulations, model retraining',
    password: 'password123',
  },
  {
    username: 'ops_mgr',
    role: 'operations_manager',
    title: 'Mine Operations Manager',
    description: 'Human-in-the-loop prescriptive recommendation approval governance & simulations',
    password: 'password123',
  },
  {
    username: 'viewer_user',
    role: 'viewer',
    title: 'MOIL Stakeholder / Observer',
    description: 'Read-only access to prospectivity maps, shortfall metrics, and data health summaries',
    password: 'password123',
  },
];

interface AuthContextType {
  user: UserProfile | null;
  token: string | null;
  role: UserRole | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (credentials: LoginRequest) => Promise<void>;
  loginAsDemo: (username: string) => Promise<void>;
  logout: () => void;
  hasRole: (allowedRoles: UserRole | UserRole[]) => boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

const TOKEN_KEY = 'moil_auth_token';
const USER_KEY = 'moil_auth_user';

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_KEY));
  const [user, setUser] = useState<UserProfile | null>(() => {
    const saved = localStorage.getItem(USER_KEY);
    if (saved) {
      try {
        return JSON.parse(saved) as UserProfile;
      } catch {
        return null;
      }
    }
    return null;
  });
  const [isLoading, setIsLoading] = useState<boolean>(true);

  // Sync token in localStorage & verify
  useEffect(() => {
    const initAuth = async () => {
      const storedToken = localStorage.getItem(TOKEN_KEY);
      if (storedToken) {
        try {
          const profile = await authApi.getCurrentUser();
          setUser(profile);
          localStorage.setItem(USER_KEY, JSON.stringify(profile));
        } catch {
          // Token invalid or expired
          localStorage.removeItem(TOKEN_KEY);
          localStorage.removeItem(USER_KEY);
          setToken(null);
          setUser(null);
        }
      }
      setIsLoading(false);
    };

    initAuth();
  }, []);

  const handleAuthSuccess = (tokenData: TokenResponse) => {
    setToken(tokenData.access_token);
    setUser(tokenData.user);
    localStorage.setItem(TOKEN_KEY, tokenData.access_token);
    localStorage.setItem(USER_KEY, JSON.stringify(tokenData.user));
  };

  const login = async (credentials: LoginRequest) => {
    setIsLoading(true);
    try {
      const tokenData = await authApi.login(credentials);
      handleAuthSuccess(tokenData);
    } finally {
      setIsLoading(false);
    }
  };

  const loginAsDemo = async (username: string) => {
    const demo = DEMO_ACCOUNTS.find((d) => d.username === username);
    if (demo) {
      await login({ username: demo.username, password: demo.password });
    }
  };

  const logout = () => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    setToken(null);
    setUser(null);
  };

  const hasRole = useCallback(
    (allowedRoles: UserRole | UserRole[]): boolean => {
      if (!user) return false;
      if (user.role === 'admin') return true; // Admin has universal bypass

      const roles = Array.isArray(allowedRoles) ? allowedRoles : [allowedRoles];
      return roles.includes(user.role);
    },
    [user]
  );

  const value: AuthContextType = {
    user,
    token,
    role: user?.role || null,
    isAuthenticated: !!token && !!user,
    isLoading,
    login,
    loginAsDemo,
    logout,
    hasRole,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = (): AuthContextType => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
