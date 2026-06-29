"use client";

import { useState } from "react";

import { useRouter } from "next/navigation";
import ConfirmModal from "@/components/ui/ConfirmModal";

export default function RegisterPage() {
  const router = useRouter();

  const [name, setName] =
    useState("");

  const [email, setEmail] =
    useState("");

  const [password, setPassword] =
    useState("");

  const [confirmPassword, setConfirmPassword] =
    useState("");

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [modalTitle, setModalTitle] = useState("");
  const [modalMessage, setModalMessage] = useState("");

  const showError = (title: string, message: string) => {
    setModalTitle(title);
    setModalMessage(message);
    setIsModalOpen(true);
  };

  const handleRegister = async () => {
    if (
      !name ||
      !email ||
      !password ||
      !confirmPassword
    ) {
      showError("Missing Information", "Please fill in all fields.");
      return;
    }

    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(email)) {
      showError("Invalid Email Format", "Please enter a valid email address (e.g., user@example.com).");
      return;
    }

    if (
      password !==
      confirmPassword
    ) {
      showError("Password Mismatch", "Passwords do not match. Please try again.");
      return;
    }

    try {

    const response =
      await fetch(
        "/api/auth/register",
        {
          method: "POST",

          headers: {
            "Content-Type":
              "application/json",
          },

          body: JSON.stringify({
            name,
            email,
            password,
          }),
        }
      );

      const data =
        await response.json();

      if (data.error || response.status === 400 || response.status === 409) {
        showError("Registration Failed", data.error || data.detail || "An error occurred during registration.");
        return;
      }

      localStorage.setItem(
        "email",
        email
      );

      localStorage.setItem(
        "name",
        name
      );

      router.push("/login");
    } catch (error) {
      console.error("Registration error:", error);
      showError("Network Error", "Could not connect to the server. Please check your connection and try again.");
    }
  };

  return (
    <div className="flex h-screen items-center justify-center bg-slate-100">
      <div className="w-[400px] rounded-2xl bg-white p-8 shadow-2xl">
        <h1 className="text-slate-800 mb-8 text-center text-3xl font-bold">
          Create Account
        </h1>

        <div className="space-y-5">
          <input
            type="text"
            placeholder="Full Name"
            value={name}
            onChange={(e) =>
              setName(
                e.target.value
              )
            }
            className="text-slate-800 w-full rounded-xl border p-4 outline-none focus:border-indigo-500"
          />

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

          <input
            type="password"
            placeholder="Confirm Password"
            value={confirmPassword}
            onChange={(e) =>
              setConfirmPassword(
                e.target.value
              )
            }
            className="text-slate-800 w-full rounded-xl border p-4 outline-none focus:border-indigo-500"
          />

          <button
            onClick={handleRegister}
            className="w-full rounded-xl bg-indigo-500 p-4 font-semibold text-white transition hover:bg-indigo-600"
          >
            Register
          </button>

          <p className="text-center text-sm text-slate-500">
            Already have an
            account?{" "}
            <button
              onClick={() =>
                router.push(
                  "/login"
                )
              }
              className="font-semibold text-indigo-500 hover:text-indigo-600"
            >
              Login
            </button>
          </p>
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
