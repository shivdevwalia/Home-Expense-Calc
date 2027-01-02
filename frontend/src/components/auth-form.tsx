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
      <section className="welcome hidden lg:flex">
        <h2>
          Household finances,
          <br />
          in one place.
        </h2>
        <p>
          Track monthly spending, manage staff salaries and see which bills
          still need paying.
        </p>
      </section>
      <section className="mx-auto flex w-full max-w-lg flex-col justify-center px-7 py-12 sm:px-12">
        <Link href="/" className="brand mb-14">
          <span>
            <House size={23} />
          </span>
          Home Expense
        </Link>
        <h1>
          {reset
            ? "Choose a new password."
            : signup
              ? "Create your account"
              : forgot
                ? "Reset your password"
                : "Welcome back"}
        </h1>
        <p className="muted mt-3">
          {forgot
            ? "Enter your account email for a recovery link."
            : signup
              ? "Use a password with at least 8 characters."
              : reset
                ? "Use at least 8 characters."
                : "Sign in to your household account."}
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
          <p role="status" aria-live="polite" className="muted empty:hidden">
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
        <div className="muted mt-6 flex flex-wrap justify-between gap-3">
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
