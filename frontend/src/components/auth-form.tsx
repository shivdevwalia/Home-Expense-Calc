"use client";
import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { House, ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api, type AuthSession } from "@/lib/api";
export function AuthForm({
  mode = "login",
}: {
  mode?: "login" | "signup" | "forgot-password" | "reset-password";
}) {
  const router = useRouter(),
    [busy, setBusy] = useState(false),
    [message, setMessage] = useState("");
  const reset = mode === "reset-password",
    forgot = mode === "forgot-password",
    signup = mode === "signup";
  useEffect(() => {
    if (!reset)
      api<AuthSession>("/auth/session")
        .then(() => router.replace("/dashboard"))
        .catch(() => {});
  }, [reset, router]);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    setBusy(true);
    setMessage("");
    try {
      const body = {
        ...(!reset ? { email: data.get("email") } : {}),
        ...(!forgot ? { password: data.get("password") } : {}),
        ...(reset
          ? { token: new URLSearchParams(location.search).get("token") }
          : {}),
      };
      const result = await api<{ message?: string }>(`/auth/${mode}`, {
        method: "POST",
        body: JSON.stringify(body),
      });
      if (forgot)
        setMessage(
          result.message || "Check your email for recovery instructions.",
        );
      else router.replace(reset ? "/" : "/dashboard");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Please try again");
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="grid min-h-screen lg:grid-cols-2">
      <section className="hidden flex-col justify-center bg-[#e6edd7] p-20 lg:flex">
        <p className="eyebrow">A little clarity. A happier home.</p>
        <h1 className="mt-5 max-w-lg text-6xl leading-tight">
          Make room for
          <br />
          what matters.
        </h1>
        <p className="muted mt-8 max-w-sm">
          Your household expenses, help, and payments. Together in one
          thoughtful space.
        </p>
      </section>
      <section className="mx-auto flex w-full max-w-lg flex-col justify-center px-8 py-16">
        <Link href="/" className="mb-14 flex items-center gap-3">
          <span className="rounded-xl bg-[#294335] p-3 text-white">
            <House size={24} />
          </span>
          <strong>
            Home Expense
            <br />
            <span className="eyebrow">Calculator</span>
          </strong>
        </Link>
        <h1>
          {reset
            ? "Choose a new password."
            : signup
              ? "A fresh start for your home."
              : forgot
                ? "Let’s get you back in."
                : "Welcome home."}
        </h1>
        <p className="muted mt-3">
          {forgot
            ? "Enter your account email for a recovery link."
            : "Your private household workspace."}
        </p>
        <form onSubmit={submit} className="mt-8 grid gap-5">
          {!reset && (
            <label>
              Email address
              <input
                name="email"
                type="email"
                autoComplete="email"
                required
                maxLength={254}
              />
            </label>
          )}
          {!forgot && (
            <label>
              {reset ? "New password" : "Password"}
              <input
                name="password"
                type="password"
                required
                minLength={signup || reset ? 8 : 1}
                maxLength={1024}
                autoComplete={
                  signup || reset ? "new-password" : "current-password"
                }
              />
            </label>
          )}
          <p role="status" aria-live="polite" className="muted">
            {message}
          </p>
          <Button disabled={busy}>
            {busy
              ? "Please wait…"
              : reset
                ? "Update password"
                : forgot
                  ? "Send recovery link"
                  : signup
                    ? "Create account"
                    : "Sign in"}
            <ArrowRight size={16} />
          </Button>
        </form>
        <div className="muted mt-6 grid gap-3">
          {mode === "login" ? (
            <>
              <Link href="/signup" className="underline">
                Create an account
              </Link>
              <Link href="/forgot-password" className="underline">
                Forgot your password?
              </Link>
            </>
          ) : (
            <Link href="/" className="underline">
              Back to sign in
            </Link>
          )}
        </div>
      </section>
    </main>
  );
}
