"use client";
import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { House, ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api, type AuthSession } from "@/lib/api";
import styles from "./account.module.css";

export function AuthForm({
  mode = "login",
}: {
  mode?: "login" | "signup" | "forgot-password" | "reset-password";
}) {
  const router = useRouter(),
    [busy, setBusy] = useState(false),
    [failed, setFailed] = useState(false),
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
    if (reset && !new URLSearchParams(location.search).get("token")) {
      setFailed(true);
      setMessage("This link is missing its reset code.");
      return;
    }
    setFailed(false);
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
      setFailed(true);
      setMessage(
        err instanceof TypeError
          ? "Couldn’t reach Home Expense. Check your connection and try again."
          : err instanceof Error
            ? err.message
            : "Please try again.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className={styles.page}>
      <header className={styles.scene}>
        <Link href="/" className={styles.brand}>
          <House size={23} />
          Home Expense
        </Link>
        <div>
          <h2>
            Household finances,
            <br />
            in one place.
          </h2>
          <p>
            Track spending, manage staff salaries and see which bills still need
            paying.
          </p>
        </div>
      </header>
      <section className={styles.form}>
        <h1>
          {reset
            ? "Choose a new password"
            : signup
              ? "Create your account"
              : forgot
                ? "Reset your password"
                : "Welcome back"}
        </h1>
        <p className={styles.intro}>
          {forgot
            ? "Enter your account email for a recovery link."
            : signup
              ? "Use a password with at least 8 characters."
              : reset
                ? "Use at least 8 characters."
                : "Sign in to your household account."}
        </p>
        <form onSubmit={submit} className="grid gap-5">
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
          {message && (
            <p
              role={failed ? "alert" : "status"}
              className={failed ? "text-sm text-red-800" : "text-sm"}
            >
              {message}
              {failed && reset && (
                <Link href="/forgot-password">Request a new recovery link</Link>
              )}
            </p>
          )}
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
        <div className="mt-3 flex flex-wrap justify-between gap-x-3">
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
