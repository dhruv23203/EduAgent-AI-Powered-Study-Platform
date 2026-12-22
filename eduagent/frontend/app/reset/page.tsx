"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { ErrorNote } from "@/components/ui";
import { api, errorText } from "@/lib/api";

export default function ResetPage() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const password = String(new FormData(event.currentTarget).get("password"));
    setBusy(true);
    setError("");
    try {
      await api.reset(new URLSearchParams(window.location.search).get("token") ?? "", password);
      router.replace("/dashboard/");
    } catch (exc) {
      setError(errorText(exc));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="mt-8 grid gap-4">
      <h1 className="text-3xl">Choose a new password</h1>
      <div>
        <label className="label" htmlFor="password">New password</label>
        <input id="password" name="password" type="password" className="field" required minLength={8} maxLength={128} autoComplete="new-password" />
        <p className="mt-1.5 text-sm text-soft">At least 8 characters. You will be signed out on other devices.</p>
      </div>
      {error && <ErrorNote>{error}</ErrorNote>}
      <button className="btn-primary" disabled={busy}>Save password</button>
    </form>
  );
}
