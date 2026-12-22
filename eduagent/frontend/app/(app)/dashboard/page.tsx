"use client";

import { ArrowRight, Check, Download, Flame, PlayCircle, Search } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { usePlan } from "@/components/app-context";
import { DayStrip, StripDay } from "@/components/day-strip";
import { Bar, ErrorNote, Spinner } from "@/components/ui";
import { api, errorText, formatDay, HeatDay, plural, PlanDetail, Today } from "@/lib/api";

export default function TodayPage() {
  const plan = usePlan();
  const [today, setToday] = useState<Today | null>(null);
  const [detail, setDetail] = useState<PlanDetail | null>(null);
  const [heat, setHeat] = useState<HeatDay[]>([]);
  const [due, setDue] = useState(0);
  const [error, setError] = useState("");
  const [moving, setMoving] = useState(false);

  const load = useCallback(() => {
    setError("");
    Promise.all([api.today(plan.id), api.plan(plan.id), api.progress(plan.id), api.revision(plan.id)])
      .then(([day, full, progress, revision]) => {
        setToday(day);
        setDetail(full);
        setHeat(progress.heatmap);
        setDue(revision.due);
      })
      .catch((exc) => setError(errorText(exc)));
  }, [plan.id]);
  useEffect(load, [load]);

  const strip = useMemo<StripDay[]>(() => {
    if (!detail || !today) return [];
    const steps = new Map(heat.map((item) => [item.date, item.steps]));
    return detail.days.map((item) => {
      const kind = item.sessions[0].kind;
      const active = (steps.get(item.date) ?? 0) > 0;
      const state = item.date === today.date ? "today" : item.date > today.date ? "ahead" : active ? "done" : "missed";
      return { date: item.date, kind, state, label: `${formatDay(item.date)}: ${item.sessions.map((session) => session.topic).join(", ")}` };
    });
  }, [detail, heat, today]);

  async function tick(task: "concepts" | "practice", done: boolean) {
    if (!today) return;
    const before = today;
    setToday({ ...today, [task]: done });
    try {
      setToday(await api.tick(plan.id, task, done));
    } catch (exc) {
      setToday(before);
      setError(errorText(exc));
    }
  }

  async function reschedule() {
    setMoving(true);
    try {
      await api.reschedule(plan.id);
      load();
    } catch (exc) {
      setError(errorText(exc));
    } finally {
      setMoving(false);
    }
  }

  if (!today || !detail) return error ? <ErrorNote onRetry={load}>{error}</ErrorNote> : <Spinner label="Loading today" />;

  const quizzes = Math.min(today.quizzes, today.quizzes_needed);
  const steps = Number(today.concepts) + Number(today.practice) + quizzes;
  const next = detail.days.filter((item) => item.date > today.date).slice(0, 6);

  return (
    <>
      {error && <div className="mb-4"><ErrorNote>{error}</ErrorNote></div>}
      <header className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
        <div>
          <p className="text-soft">{formatDay(today.date, { weekday: "long", day: "numeric", month: "long" })}</p>
          <h1 className="mt-1 text-[1.75rem] leading-tight sm:text-4xl">{plan.status === "completed" ? "This exam has passed" : today.complete ? "Today is done" : `Day ${today.day.day} of ${today.total_days}`}</h1>
        </div>
        <p className="flex items-center gap-2 font-semibold">
          <Flame className={`h-6 w-6 ${today.streak ? "text-marigold" : "text-line"}`} aria-hidden /> {today.streak ? `${today.streak}-day streak` : "No streak yet"}
        </p>
      </header>

      <div className="mt-6"><DayStrip days={strip} exam={formatDay(plan.exam_date)} /></div>

      {today.missed_days > 0 && (
        <div className="mt-6 flex flex-wrap items-center gap-3 rounded-2xl bg-marigold/15 p-4">
          <p className="min-w-0 flex-1 basis-56"><b>{plural(today.missed_days, "day")} missed.</b> Spread the topics you have not studied over the days you have left.</p>
          <button type="button" className="btn-quiet" disabled={moving} onClick={reschedule}>{moving ? "Updating" : "Catch me up"}</button>
        </div>
      )}

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem] lg:items-start">
        <section aria-label="Today's sessions" className="grid gap-4">
          {today.day.sessions.map((session, index) => {
            const query = encodeURIComponent(`${plan.title} ${session.topic} ${session.kind === "learn" ? session.subtopic : ""}`);
            return (
              <article key={index} className="card p-5">
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-soft">
                  <span className="font-semibold text-fern">{session.stage ?? (session.kind === "final" ? "Final revision" : "Weekly review")}</span>
                  <span>{session.hours} h</span>
                  {session.priority === "High" && <span className="font-medium text-marigold-ink">High priority</span>}
                </div>
                <h2 className="mt-1.5 text-xl">{session.kind === "learn" ? session.subtopic : session.topic}</h2>
                {session.kind === "learn" && session.subtopic !== session.topic && <p className="text-soft">{session.topic}</p>}
                <p className="mt-3">{session.activity}</p>
                <ul className="mt-3 list-disc space-y-1 pl-5 marker:text-fern">{session.focus.map((point) => <li key={point}>{point}</li>)}</ul>
                <div className="mt-4 flex flex-wrap gap-2">
                  <a className="btn-quiet" href={`https://www.youtube.com/results?search_query=${query}`} target="_blank" rel="noreferrer"><PlayCircle className="h-4 w-4" aria-hidden /> Find videos</a>
                  <a className="btn-quiet" href={`https://www.google.com/search?q=${query}+practice+questions`} target="_blank" rel="noreferrer"><Search className="h-4 w-4" aria-hidden /> Find practice</a>
                </div>
              </article>
            );
          })}
        </section>

        <section aria-labelledby="checklist" className="card p-5 lg:sticky lg:top-6">
          <div className="flex items-baseline justify-between"><h2 id="checklist" className="text-lg">Finish today</h2><span className="text-sm text-soft">{steps} of {today.quizzes_needed + 2}</span></div>
          <div className="mt-3"><Bar value={(100 * steps) / (today.quizzes_needed + 2)} label="Today's progress" /></div>
          <div className="mt-4 grid gap-1">
            <Tick done={today.concepts} onChange={(done) => tick("concepts", done)}>Studied the concepts</Tick>
            <Tick done={today.practice} onChange={(done) => tick("practice", done)}>Solved practice problems</Tick>
            <div className="flex min-h-12 items-center gap-3 px-1">
              <span className="flex gap-1" aria-hidden>{Array.from({ length: today.quizzes_needed }, (_, i) => <span key={i} className={`h-6 w-2 rounded-sm ${i < quizzes ? "bg-fern" : "bg-line"}`} />)}</span>
              {quizzes} of {today.quizzes_needed} quizzes
            </div>
          </div>
          <Link href="/quiz/" className="btn-primary mt-3 w-full">{today.quizzes ? "Next quiz" : "Start a quiz"} <ArrowRight className="h-4 w-4" aria-hidden /></Link>
          {due > 0 && <Link href="/revision/" className="btn-quiet mt-2 w-full">Revise {plural(due, "missed question")}</Link>}
          <p className="mt-3 text-sm text-soft">{today.complete ? "Streak counted. See you tomorrow." : "Finish all five to keep your streak."}</p>
        </section>
      </div>

      {next.length > 0 && (
        <section className="mt-10">
          <h2 className="text-xl">Coming up</h2>
          <ol className="mt-3 divide-y divide-line border-y border-line">
            {next.map((item) => (
              <li key={item.date} className="grid grid-cols-[6.5rem_minmax(0,1fr)] gap-3 py-3">
                <span className="text-soft">{formatDay(item.date, { weekday: "short", day: "numeric", month: "short" })}</span>
                <span className="min-w-0 break-words">{item.sessions.map((session) => (session.kind === "learn" ? session.subtopic : `${session.subtopic}: ${session.topic}`)).join(" · ")}</span>
              </li>
            ))}
          </ol>
        </section>
      )}

      <div className="mt-6 flex flex-wrap gap-2">
        <a className="btn-quiet" href={`/api/plans/${plan.id}/export/plan.txt`} download><Download className="h-4 w-4" aria-hidden /> Full plan</a>
        <a className="btn-quiet" href={`/api/plans/${plan.id}/export/flashcards.csv`} download><Download className="h-4 w-4" aria-hidden /> Flashcards (CSV)</a>
      </div>
    </>
  );
}

function Tick({ done, onChange, children }: { done: boolean; onChange: (done: boolean) => void; children: React.ReactNode }) {
  return (
    <label className="flex min-h-12 cursor-pointer items-center gap-3 rounded-xl px-1 hover:bg-sunk">
      <input type="checkbox" className="peer sr-only" checked={done} onChange={(event) => onChange(event.target.checked)} />
      <span className={`grid h-6 w-6 shrink-0 place-items-center rounded-md border-2 peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-fern ${done ? "border-fern bg-fern text-on-fern" : "border-soft"}`}>
        {done && <Check className="h-4 w-4" aria-hidden />}
      </span>
      {children}
    </label>
  );
}
