"use client";

import { Plus, Trash2 } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useApp } from "@/components/app-context";
import { ErrorNote } from "@/components/ui";
import { api, errorText, formatDay, Plan, plural } from "@/lib/api";

export default function PlansPage() {
  const router = useRouter();
  const { plans, plan: current, choosePlan, refresh } = useApp();
  const [error, setError] = useState("");

  function open(plan: Plan) {
    choosePlan(plan.id);
    router.push("/dashboard/");
  }

  async function remove(plan: Plan) {
    if (!window.confirm(`Delete "${plan.title}"? Its quizzes, streak and progress are deleted too.`)) return;
    try {
      await api.deletePlan(plan.id);
      await refresh();
    } catch (exc) {
      setError(errorText(exc));
    }
  }

  return (
    <>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-[1.75rem] sm:text-4xl">My plans</h1>
        <Link href="/setup/" className="btn-primary"><Plus className="h-4 w-4" aria-hidden /> New plan</Link>
      </div>
      {error && <div className="mb-4"><ErrorNote>{error}</ErrorNote></div>}
      {!plans.length && <p className="card p-5">You have no plans yet. Create one from your syllabus to get started.</p>}
      <ul className="grid gap-4 md:grid-cols-2">
        {plans.map((plan) => (
          <li key={plan.id} className={`card flex flex-col p-5 ${plan.id === current?.id ? "border-fern" : ""}`}>
            <div className="flex items-start gap-2">
              <div className="min-w-0 flex-1">
                <h2 className="break-words text-xl">{plan.title}</h2>
                <p className="text-soft">Exam {formatDay(plan.exam_date, { day: "numeric", month: "long", year: "numeric" })}{plan.status === "completed" ? ", finished" : `, ${plural(plan.days_left, "day")} left`}</p>
              </div>
              <button type="button" onClick={() => remove(plan)} aria-label={`Delete ${plan.title}`} className="-mr-2 -mt-2 grid h-11 w-11 shrink-0 place-items-center rounded-xl text-soft hover:bg-brick/10 hover:text-brick"><Trash2 className="h-5 w-5" aria-hidden /></button>
            </div>
            <p className="mb-4 mt-3 line-clamp-2 text-soft">{plan.topics.join(", ")}</p>
            <button type="button" className={`mt-auto ${plan.id === current?.id ? "btn-primary" : "btn-quiet"}`} onClick={() => open(plan)}>{plan.id === current?.id ? "Continue" : "Switch to this plan"}</button>
          </li>
        ))}
      </ul>
    </>
  );
}
