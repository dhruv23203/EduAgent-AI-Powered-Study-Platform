"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import { useApp } from "@/components/app-context";
import { Bar, ErrorNote, PageTitle } from "@/components/ui";
import { api, errorText } from "@/lib/api";

export default function AccountPage() {
  const { user } = useApp();
  const [dark, setDark] = useState(false);
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState("");

  useEffect(() => setDark(document.documentElement.classList.contains("dark")), []);

  function theme(next: boolean) {
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    localStorage.setItem("theme", next ? "dark" : "light");
  }

  async function leave(action: () => Promise<void>) {
    try {
      await action();
      localStorage.removeItem("plan");
      window.location.assign("/");
    } catch (exc) {
      setError(errorText(exc));
    }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <PageTitle title={user.name}>{user.email}</PageTitle>
      {error && <div className="mb-4"><ErrorNote>{error}</ErrorNote></div>}
      <section className="card p-5">
        <h2 className="text-lg">AI requests today</h2>
        <p className="mb-3 mt-1 text-soft">{user.ai.used} of {user.ai.limit} used. They reset at midnight UTC.</p>
        <Bar value={(100 * user.ai.used) / user.ai.limit} label="AI requests used" />
      </section>
      <section className="card mt-4 flex items-center justify-between gap-4 p-5">
        <h2 className="text-lg" id="dark">Dark mode</h2>
        <button type="button" role="switch" aria-checked={dark} aria-labelledby="dark" onClick={() => theme(!dark)} className={`flex h-8 w-14 items-center rounded-full p-1 transition-colors ${dark ? "bg-fern" : "bg-soft/50"}`}>
          <span className={`h-6 w-6 rounded-full bg-card transition-transform ${dark ? "translate-x-6" : ""}`} />
        </button>
      </section>
      <section className="mt-6 flex flex-wrap gap-2">
        <button type="button" className="btn-quiet" onClick={() => leave(api.logout)}>Sign out</button>
        <button type="button" className="btn-quiet" onClick={() => leave(api.logoutEverywhere)}>Sign out on all devices</button>
        <Link href="/privacy/" className="btn-quiet">Privacy</Link>
      </section>
      <section className="mt-10 border-t border-line pt-6">
        <h2 className="text-lg">Delete account</h2>
        <p className="mt-1 text-soft">Your plans, uploads, quizzes and chats are erased. This cannot be undone.</p>
        <form className="mt-4 flex flex-col gap-2 sm:flex-row" onSubmit={(event: FormEvent) => { event.preventDefault(); leave(() => api.deleteAccount(confirm)); }}>
          <input className="field sm:flex-1" type="email" required value={confirm} onChange={(event) => setConfirm(event.target.value)} aria-label="Type your email to confirm" placeholder="Type your email to confirm" autoComplete="off" />
          <button className="btn-danger" disabled={confirm.trim().toLowerCase() !== user.email}>Delete account</button>
        </form>
      </section>
    </div>
  );
}
