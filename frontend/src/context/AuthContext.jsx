import { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  clearStoredToken,
  fetchCurrentUser,
  getStoredToken,
  loginUser,
  logoutUser,
  setStoredToken,
  signupUser,
  updatePreferredLanguage,
} from "../api/authApi";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => getStoredToken());
  const [user, setUser] = useState(null);
  const [initializing, setInitializing] = useState(() => Boolean(getStoredToken()));
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const existingToken = getStoredToken();
    if (!existingToken) {
      setInitializing(false);
      return;
    }

    let cancelled = false;
    fetchCurrentUser(existingToken)
      .then((profile) => {
        if (cancelled) return;
        setToken(existingToken);
        setUser(profile);
      })
      .catch((err) => {
        if (cancelled) return;
        clearStoredToken();
        setToken(null);
        setUser(null);
        if (err.status === 401) {
          setNotice("Your previous session expired or was signed out. Please log in again.");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setInitializing(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const applyAuthSuccess = useCallback((authPayload) => {
    setStoredToken(authPayload.access_token);
    setToken(authPayload.access_token);
    setUser(authPayload.user);
    setNotice("");
    return authPayload.user;
  }, []);

  const login = useCallback(
    async (credentials) => {
      const data = await loginUser(credentials);
      return applyAuthSuccess(data);
    },
    [applyAuthSuccess]
  );

  const signup = useCallback(
    async (details) => {
      const data = await signupUser(details);
      return applyAuthSuccess(data);
    },
    [applyAuthSuccess]
  );

  const verifySession = useCallback(async () => {
    if (!token) {
      throw new Error("No active JWT token found.");
    }
    try {
      const profile = await fetchCurrentUser(token);
      setUser(profile);
      return profile;
    } catch (err) {
      if (err.status === 401) {
        clearStoredToken();
        setToken(null);
        setUser(null);
        setNotice("Your JWT session is no longer valid. Please sign in again.");
      }
      throw err;
    }
  }, [token]);

  const logout = useCallback(async () => {
    const activeToken = token;
    clearStoredToken();
    setToken(null);
    setUser(null);
    if (activeToken) {
      try {
        await logoutUser(activeToken);
      } catch {
        // Local token is already cleared; ignore network/expired errors during sign-out.
      }
    }
  }, [token]);

  const clearNotice = useCallback(() => setNotice(""), []);

  const changePreferredLanguage = useCallback(
    async (preferredLanguage) => {
      if (!token) {
        throw new Error("No active JWT token found.");
      }
      const updatedUser = await updatePreferredLanguage(token, preferredLanguage);
      setUser(updatedUser);
      return updatedUser;
    },
    [token]
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isAuthenticated: Boolean(user && token),
        initializing,
        notice,
        login,
        signup,
        logout,
        verifySession,
        changePreferredLanguage,
        clearNotice,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside an AuthProvider");
  }
  return ctx;
}
