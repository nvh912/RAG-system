"use client";

import { useState } from "react";

import { useRouter } from "next/navigation";

import { useAuthStore } from "@/stores/authStore";
import ConfirmModal from "@/components/ui/ConfirmModal";

export default function LoginPage() {
  const router = useRouter();
  const { login } = useAuthStore();

  const [email, setEmail] =
    useState("");

  const [password, setPassword] =
    useState("");

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [modalTitle, setModalTitle] = useState("");
  const [modalMessage, setModalMessage] = useState("");

  const showError = (title: string, message: string) => {
    setModalTitle(title);
    setModalMessage(message);
    setIsModalOpen(true);
  };

  const handleLogin = async () => {
    if (!email || !password) {
      showError("Missing Information", "Please enter both email and password.");
      return;
    }

    try {
      const response =
        await fetch(
          "/api/auth/login",
          {
            method: "POST",

            credentials: "include",

            headers: {
              "Content-Type": "application/json",
            },

            body: JSON.stringify({
              email,
              password,
            }),
          }
        );

      const data =
        await response.json();

      if (!response.ok || data.error) {
        showError("Authentication Failed", "Invalid email or password.");
        return;
      }

      login(
        data.user.email,
        data.user.name,
        data.token
      );

      router.push("/chat");

    } catch (error) {
      console.error("Login error:", error);
      showError("Network Error", "Could not connect to the server. Please check your connection and try again.");
    }
  };

  return (
    <div className="flex h-screen items-center justify-center bg-slate-100">
      <div className="w-[400px] rounded-2xl bg-white p-8 shadow-2xl">
        <div className="mb-8 text-center">
          <h1 className="text-3xl font-bold text-slate-800">
            RAG Assistant
          </h1>

          <p className="mt-3 text-sm text-slate-500">
            Don&apos;t have an account?{" "}
            <button
              onClick={() =>
                router.push("/register")
              }
              className="font-semibold text-indigo-500 transition hover:text-indigo-600"
            >
              Register
            </button>
          </p>
        </div>

        <div className="space-y-5">
          <input
            type="email"
            placeholder="Email"
            value={email}
            onChange={(e) =>
              setEmail(
                e.target.value
              )
            }
            className="text-slate-800 w-full rounded-xl border p-4 outline-none focus:border-indigo-500"
          />

          <input
            type="password"
            placeholder="Password"
            value={password}
            onChange={(e) =>
              setPassword(
                e.target.value
              )
            }
            className="text-slate-800 w-full rounded-xl border p-4 outline-none focus:border-indigo-500"
          />

          <button
            onClick={handleLogin}
            className="w-full rounded-xl bg-indigo-500 p-4 font-semibold text-white transition hover:bg-indigo-600"
          >
            Login
          </button>
        </div>
      </div>
      
      <ConfirmModal
        isOpen={isModalOpen}
        title={modalTitle}
        message={modalMessage}
        confirmText="Got it"
        cancelText="Close"
        onConfirm={() => setIsModalOpen(false)}
        onCancel={() => setIsModalOpen(false)}
        isDestructive={false}
      />
    </div>
    
  );
}