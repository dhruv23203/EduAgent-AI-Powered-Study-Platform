"use client";

import { usePathname, useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, ApiError, errorText, Plan, User } from "@/lib/api";
import { ErrorNote, Spinner } from "./ui";

type AppState = { user: User; plans: Plan[]; plan: Plan | null; choosePlan: (id: number) => void; refresh: () => Promise<void> };
const Context = createContext<AppState | null>(null);
const KEY = "plan";

export function useApp() {
  const value = useContext(Context);
  if (!value) throw new Error("useApp needs AppProvider");
  return value;
}

/** For pages that only make sense inside a plan. The app layout guarantees one. */
export function usePlan() {
  return useApp().plan as Plan;
}

export function AppProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const path = usePathname();
  const [user, setUser] = useState<User | null>(null);
  const [plans, setPlans] = useState<Plan[]>([]);
  const [chosen, setChosen] = useState<number | null>(null);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      const [profile, rows] = await Promise.all([api.me(), api.plans()]);
      setUser(profile);
      setPlans(rows);
      setError("");
    } catch (exc) {
      if (exc instanceof ApiError && exc.status === 401) router.replace("/login/");
      else setError(errorText(exc));
    }
  }, [router]);

  useEffect(() => {
    setChosen(Number(localStorage.getItem(KEY)) || null);
    refresh();
  }, [refresh]);

  const choosePlan = useCallback((id: number) => {
    localStorage.setItem(KEY, String(id));
    setChosen(id);
  }, []);

  const plan = plans.find((item) => item.id === chosen) ?? plans.find((item) => item.status === "active") ?? plans[0] ?? null;
  const planless = /^\/(plans|setup|account|chat)/.test(path);
  const needsPlan = !!user && !plan && !planless;

  useEffect(() => {
    if (needsPlan) router.replace("/setup/");
  }, [needsPlan, router]);

  if (!user && error) {
    return (
      <div className="mx-auto max-w-lg p-6">
        <ErrorNote onRetry={refresh}>{error}</ErrorNote>
      </div>
    );
  }
  if (!user || needsPlan) {
    return (
      <div className="grid min-h-dvh place-items-center">
        <Spinner label="Opening your study space" />
      </div>
    );
  }
  return <Context.Provider value={{ user, plans, plan, choosePlan, refresh }}>{children}</Context.Provider>;
}
