import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useTheme } from "@/context/ThemeContext";
import {
  ApiRequestError,
  fetchCurrentUser,
  loginUser,
  logoutAllSessions,
  logoutUser,
  registerUser,
} from "@/lib/api-client";
import type { AuthResponse, LoginPayload, RegisterPayload, UserProfile } from "@/types/auth";

interface AuthContextValue {
  user: UserProfile | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (payload: LoginPayload) => Promise<AuthResponse>;
  register: (payload: RegisterPayload) => Promise<AuthResponse>;
  logout: () => Promise<void>;
  logoutAll: () => Promise<void>;
  refreshUser: () => Promise<UserProfile | null>;
  setUser: (next: UserProfile | null) => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const { setTheme } = useTheme();
  const [user, setUserState] = useState<UserProfile | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const applyUser = useCallback(
    (nextUser: UserProfile | null) => {
      setUserState(nextUser);
      if (nextUser?.preferences?.theme) {
        setTheme(nextUser.preferences.theme);
      }
    },
    [setTheme],
  );

  const refreshUser = useCallback(async (): Promise<UserProfile | null> => {
    try {
      const profile = await fetchCurrentUser();
      applyUser(profile);
      return profile;
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 401) {
        setUserState(null);
        return null;
      }
      setUserState(null);
      return null;
    }
  }, [applyUser]);

  useEffect(() => {
    const controller = new AbortController();

    fetchCurrentUser(controller.signal)
      .then((profile) => {
        applyUser(profile);
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setUserState(null);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setIsLoading(false);
        }
      });

    return () => controller.abort();
  }, [applyUser]);

  const login = useCallback(
    async (payload: LoginPayload): Promise<AuthResponse> => {
      const response = await loginUser(payload);
      applyUser(response.user);
      return response;
    },
    [applyUser],
  );

  const register = useCallback(
    async (payload: RegisterPayload): Promise<AuthResponse> => {
      const response = await registerUser(payload);
      applyUser(response.user);
      return response;
    },
    [applyUser],
  );

  const logout = useCallback(async (): Promise<void> => {
    try {
      await logoutUser();
    } finally {
      setUserState(null);
    }
  }, []);

  const logoutAll = useCallback(async (): Promise<void> => {
    try {
      await logoutAllSessions();
    } finally {
      setUserState(null);
    }
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isLoading,
      isAuthenticated: user !== null,
      login,
      register,
      logout,
      logoutAll,
      refreshUser,
      setUser: applyUser,
    }),
    [user, isLoading, login, register, logout, logoutAll, refreshUser, applyUser],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside an AuthProvider");
  }
  return ctx;
}
