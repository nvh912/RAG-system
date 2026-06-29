import { create } from "zustand";

type User = {
  email: string;
  username: string;
};

type AuthStore = {
  user: User | null;
  token: string | null;
  hydrated: boolean;

  login: (
    email: string,
    username: string,
    token: string
  ) => void;

  logout: () => void;

  loadAuth: () => void;
};

export const useAuthStore =
  create<AuthStore>((set) => ({
    user: null,
    token: null,
    hydrated: false,

    login: (email, username, token) => {
      localStorage.setItem(
        "email",
        email
      );
      localStorage.setItem(
        "username",
        username
      );
      localStorage.setItem(
        "token",
        token
      );

      set({
        user: { email, username },
        token,
        hydrated: true,
      });
    },

    logout: async () => {
      await fetch("/api/auth/logout", {
        method: "POST",
        credentials: "include",
      });
      localStorage.removeItem("email");
      localStorage.removeItem("username");
      localStorage.removeItem("token");
      localStorage.removeItem("rag-chat-storage");
      set({ user: null, token: null });
    },

    loadAuth: async () => {
      const token = localStorage.getItem("token");
      const email = localStorage.getItem("email");
      const username = localStorage.getItem("username");

      if (!token || token === "undefined" || token === "null") {
        set({ user: null, token: null, hydrated: true });
        return;
      }

      set({
        user: { email: email!, username: username! },
        token,
        hydrated: true,
      });
    },
  }));