"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useRef, useState } from "react";
import { ErrorNote } from "@/components/ui";
import { api, errorText, SiteConfig } from "@/lib/api";
import Link from "next/link";

declare global {
  interface Window {
    google?: { accounts: { id: { initialize: (options: object) => void; renderButton: (element: HTMLElement, options: object) => void } } };
  }
}

type View = "signup" | "login" | "forgot";
const COPY: Record<View, { title: string; button: string }> = {
  signup: { title: "Create your account", button: "Create account" },
  login: { title: "Welcome back", button: "Sign in" },
  forgot: { title: "Reset your password", button: "Email me a link" },
};

export default function LoginPage() {
  const router = useRouter();
  const [view, setView] = useState<View>("login");
  const [config, setConfig] = useState<SiteConfig | null>(null);
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const google = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("mode") === "signup") setView("signup");
    api.config().then(setConfig).catch(() => {});
  }, []);

  useEffect(() => {
    if (!config?.google_client_id) return;
    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.onload = () => {
      if (!window.google || !google.current) return;
      window.google.accounts.id.initialize({
        client_id: config.google_client_id,
        callback: ({ credential }: { credential: string }) => api.google(credential).then(() => router.replace("/dashboard/")).catch((exc) => setError(errorText(exc))),
      });
      window.google.accounts.id.renderButton(google.current, { theme: "outline", size: "large", width: Math.min(google.current.clientWidth, 400), text: "continue_with" });
    };
    document.head.appendChild(script);
    return () => script.remove();
  }, [config, router]);

  function change(next: View) {
    setView(next);
    setError("");
    setNotice("");
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const [name, email, password] = ["name", "email", "password"].map((key) => String(form.get(key) ?? ""));
    setBusy(true);
    setError("");
    try {
      if (view === "forgot") setNotice((await api.forgot(email)).message);
      else {
        await (view === "signup" ? api.signup(name, email, password) : api.login(email, password));
        router.replace("/dashboard/");
      }
    } catch (exc) {
      setError(errorText(exc));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <h1 className="mt-8 text-3xl">{COPY[view].title}</h1>
      <div className={config?.google_client_id && view !== "forgot" ? "mt-6" : "hidden"}>
        <div ref={google} className="min-h-11" />
        <p className="mt-4 text-center text-sm text-soft">or use your email</p>
      </div>
      <form onSubmit={submit} className="mt-6 grid gap-4">
        {view === "signup" && <div><label className="label" htmlFor="name">Name</label><input id="name" name="name" className="field" autoComplete="name" required maxLength={80} /></div>}
        <div><label className="label" htmlFor="email">Email</label><input id="email" name="email" type="email" className="field" autoComplete="email" required /></div>
        {view !== "forgot" && (
          <div>
            <div className="flex justify-between"><label className="label" htmlFor="password">Password</label><button type="button" className="mb-1.5 text-sm font-semibold text-fern" onClick={() => setShow(!show)}>{show ? "Hide" : "Show"}</button></div>
            <input id="password" name="password" type={show ? "text" : "password"} className="field" required minLength={view === "signup" ? 8 : undefined} maxLength={128} autoComplete={view === "signup" ? "new-password" : "current-password"} aria-describedby={view === "signup" ? "hint" : undefined} />
            {view === "signup" && <p id="hint" className="mt-1.5 text-sm text-soft">At least 8 characters. A few random words work well.</p>}
          </div>
        )}
        {error && <ErrorNote>{error}</ErrorNote>}
        {notice && <p role="status" className="rounded-xl bg-fern/10 p-4">{notice}</p>}
        <button className="btn-primary" disabled={busy}>{busy ? "One moment" : COPY[view].button}</button>
      </form>
      <div className="mt-5 flex flex-wrap justify-between gap-2">
        <button type="button" className="min-h-11 font-semibold text-fern" onClick={() => change(view === "login" ? "signup" : "login")}>{view === "login" ? "Create an account" : view === "signup" ? "I already have an account" : "Back to sign in"}</button>
        {view === "login" && config?.password_reset && <button type="button" className="min-h-11 font-semibold text-fern" onClick={() => change("forgot")}>Forgot password?</button>}
      </div>
      {view === "signup" && <p className="mt-3 text-sm text-soft">See what we store and why in our <Link className="font-semibold text-fern underline" href="/privacy/">privacy notes</Link>.</p>}
    </>
  );
}
