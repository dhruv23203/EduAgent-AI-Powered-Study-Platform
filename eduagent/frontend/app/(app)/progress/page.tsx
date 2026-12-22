"use client";

import { Award, Lock } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useApp, usePlan } from "@/components/app-context";
import { Bar, ErrorNote, PageTitle, Spinner } from "@/components/ui";
import { Advice, api, day, errorText, formatDay, HeatDay, plural, Progress } from "@/lib/api";

export default function ProgressPage() {
  const plan = usePlan();
  const { refresh } = useApp();
  const [data, setData] = useState<Progress | null>(null);
  const [advice, setAdvice] = useState<Advice | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    setError("");
    api.progress(plan.id).then(setData).catch((exc) => setError(errorText(exc)));
    // Loaded separately, so slow AI feedback never holds up the page.
    api.advice(plan.id).then(setAdvice).catch(() => setAdvice(null));
  }, [plan.id]);
  useEffect(load, [load]);

  async function recover() {
    try {
      setData(await api.recoverStreak(plan.id));
      refresh();
    } catch (exc) {
      setError(errorText(exc));
    }
  }

  if (!data) return error ? <ErrorNote onRetry={load}>{error}</ErrorNote> : <Spinner label="Loading your progress" />;

  return (
    <>
      <PageTitle title="Progress">{data.questions ? `${plural(data.questions, "question")} answered in ${plan.title}.` : "Your results will appear here after your first quiz."}</PageTitle>
      {error && <div className="mb-4"><ErrorNote>{error}</ErrorNote></div>}

      <dl className="grid grid-cols-3 gap-3">
        {[["Accuracy", data.accuracy === null ? "–" : `${Math.round(data.accuracy)}%`], ["Streak", `${data.streak}d`], ["Coins", data.coins]].map(([label, value]) => (
          <div key={label} className="card flex flex-col-reverse p-4"><dt className="text-sm text-soft">{label}</dt><dd className="font-display text-2xl font-semibold sm:text-3xl">{value}</dd></div>
        ))}
      </dl>

      {advice && data.questions > 0 && (
        <section className="mt-8 rounded-2xl bg-fern/10 p-5">
          <h2 className="text-xl">What to work on</h2>
          <p className="mt-2">{advice.insight}</p>
          {advice.feedback.map((item) => (
            <div key={item.topic} className="mt-4 border-t border-fern/20 pt-4">
              <h3 className="font-semibold">{item.topic}</h3>
              <p className="mt-1 text-soft">{item.diagnosis}</p>
              <ul className="mt-2 list-disc space-y-1 pl-5 marker:text-fern">{item.next_steps.map((step) => <li key={step}>{step}</li>)}</ul>
            </div>
          ))}
        </section>
      )}

      {data.topics.length > 0 && (
        <section className="mt-10">
          <h2 className="text-xl">Accuracy by topic</h2>
          <p className="text-soft">Weakest first.</p>
          <ul className="mt-4 grid gap-4">
            {data.topics.map((row) => (
              <li key={row.topic}>
                <div className="mb-1.5 flex justify-between gap-3"><span className="min-w-0 break-words font-medium">{row.topic}</span><span className="shrink-0 text-soft">{row.correct} of {row.total}, {Math.round(row.accuracy)}%</span></div>
                <Bar value={row.accuracy} tone={row.accuracy < 60 ? "brick" : row.accuracy < 80 ? "marigold" : "fern"} label={row.topic} />
              </li>
            ))}
          </ul>
        </section>
      )}
      {data.questions > 0 && data.not_started.length > 0 && <p className="mt-5 text-soft"><b className="text-ink">Not quizzed yet:</b> {data.not_started.join(", ")}</p>}
      {!data.questions && <Link href="/quiz/" className="btn-primary mt-6">Take your first quiz</Link>}

      <section className="mt-10">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-xl">Study days</h2>
          {data.recovery.available && <button type="button" className="btn-quiet" onClick={recover}>Recover yesterday for {data.recovery.cost} coins</button>}
        </div>
        <Heatmap days={data.heatmap} />
      </section>

      <section className="mt-10">
        <h2 className="text-xl">Badges</h2>
        <ul className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {data.badges.map((badge) => (
            <li key={badge.name} className={`flex items-center gap-3 rounded-2xl p-4 ${badge.earned ? "bg-marigold/15" : "border border-dashed border-line"}`}>
              {badge.earned ? <Award className="h-7 w-7 shrink-0 text-marigold-ink" aria-hidden /> : <Lock className="h-6 w-6 shrink-0 text-soft" aria-hidden />}
              <span><b className="block font-semibold">{badge.name}</b><span className="text-sm text-soft">{badge.earned ? "Earned" : badge.goal}</span></span>
            </li>
          ))}
        </ul>
      </section>

      {data.recent.length > 0 && (
        <section className="mt-10">
          <h2 className="text-xl">Recent quizzes</h2>
          <ul className="mt-3 divide-y divide-line border-y border-line">
            {data.recent.map((run) => <li key={run.id} className="flex justify-between gap-4 py-3"><span className="min-w-0"><span className="block break-words">{run.topic}</span><span className="text-sm text-soft">{formatDay(run.date)}</span></span><span className="shrink-0">{run.correct} of {run.total}</span></li>)}
          </ul>
        </section>
      )}
    </>
  );
}

const SHADES = ["bg-sunk", "bg-fern/25", "bg-fern/40", "bg-fern/60", "bg-fern/80", "bg-fern"];

function Heatmap({ days }: { days: HeatDay[] }) {
  const lead = days.length ? (day(days[0].date).getDay() + 6) % 7 : 0;
  return (
    <div className="mt-3 overflow-x-auto">
      <div className="grid w-max grid-flow-col grid-rows-7 gap-1">
        {Array.from({ length: lead }, (_, index) => <span key={index} />)}
        {days.map((item) => {
          const text = `${formatDay(item.date)}: ${item.recovered ? "recovered" : `${item.steps} of 5 steps`}`;
          return <span key={item.date} role="img" aria-label={text} title={text} className={`h-5 w-5 rounded ${item.recovered ? "bg-marigold" : SHADES[item.steps]}`} />;
        })}
      </div>
      <p className="mt-2 text-sm text-soft">Darker means more of the day&apos;s five steps were done.</p>
    </div>
  );
}
