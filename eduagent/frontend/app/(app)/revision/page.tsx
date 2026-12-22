"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useApp, usePlan } from "@/components/app-context";
import { Mistakes } from "@/components/mistakes";
import { QuizReview, QuizRunner } from "@/components/quiz-runner";
import { ErrorNote, PageTitle, Spinner } from "@/components/ui";
import { api, errorText, formatDay, plural, Quiz, Revision } from "@/lib/api";

export default function RevisionPage() {
  const plan = usePlan();
  const { refresh } = useApp();
  const [data, setData] = useState<Revision | null>(null);
  const [quiz, setQuiz] = useState<Quiz | null>(null);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    setError("");
    api.revision(plan.id).then(setData).catch((exc) => setError(errorText(exc)));
  }, [plan.id]);
  useEffect(load, [load]);

  async function start() {
    setStarting(true);
    setError("");
    try {
      setQuiz(await api.startQuiz(plan.id, "revision"));
    } catch (exc) {
      setError(errorText(exc));
    } finally {
      setStarting(false);
    }
  }

  function close() {
    setQuiz(null);
    load();
    refresh();
  }

  if (quiz) {
    return (
      <QuizRunner key={quiz.id} quiz={quiz}>
        {(done) => (
          <div className="mx-auto max-w-2xl">
            <h1 className="text-5xl">{done.result!.correct} of {done.result!.total}</h1>
            <p className="mt-3 text-lg">{done.result!.correct === done.result!.total ? "All recalled. Each one now waits longer before it returns." : "The ones you missed come back tomorrow. The rest wait longer."}</p>
            <button type="button" className="btn-primary mt-6" onClick={close}>Done</button>
            <QuizReview quiz={done} />
          </div>
        )}
      </QuizRunner>
    );
  }
  if (!data) return error ? <ErrorNote onRetry={load}>{error}</ErrorNote> : <Spinner label="Loading revision" />;

  return (
    <>
      <PageTitle title={data.due ? `${plural(data.due, "question")} to revise` : "Nothing due today"}>
        Questions you miss return after 1, 3, 7, 16 and 35 days. Get one right each time and it is mastered.
      </PageTitle>
      {error && <div className="mb-4"><ErrorNote>{error}</ErrorNote></div>}

      {data.due > 0 ? (
        <section className="card p-5">
          <ul className="flex flex-wrap gap-2">
            {data.topics.map((item) => <li key={item.topic} className="rounded-lg bg-sunk px-3 py-1.5">{item.topic} <b>{item.count}</b></li>)}
          </ul>
          <button type="button" className="btn-primary mt-4 w-full sm:w-auto" disabled={starting} onClick={start}>{starting ? "Opening" : "Start revising"}</button>
        </section>
      ) : (
        <section className="card p-5">
          <p>{data.upcoming.length ? `Next up: ${plural(data.upcoming[0].count, "question")} on ${formatDay(data.upcoming[0].date, { weekday: "long", day: "numeric", month: "short" })}.` : "Take a quiz. Anything you miss will show up here the next day."}</p>
          <Link href="/quiz/" className="btn-primary mt-4">Take a quiz</Link>
        </section>
      )}

      <dl className="mt-6 grid grid-cols-3 gap-3 text-center">
        {[["Due", data.due], ["Scheduled", data.upcoming.reduce((sum, item) => sum + item.count, 0)], ["Mastered", data.mastered]].map(([label, value]) => (
          <div key={label} className="flex flex-col-reverse rounded-2xl bg-sunk p-3"><dt className="text-sm text-soft">{label}</dt><dd className="font-display text-2xl font-semibold">{value}</dd></div>
        ))}
      </dl>

      {data.mistakes.length > 0 && (
        <section className="mt-10">
          <h2 className="mb-3 text-xl">Recent mistakes</h2>
          <Mistakes items={data.mistakes} />
        </section>
      )}
      {data.history.length > 0 && (
        <section className="mt-10">
          <h2 className="text-xl">Past revisions</h2>
          <ul className="mt-3 divide-y divide-line border-y border-line">
            {data.history.map((item) => <li key={item.id} className="flex justify-between py-3"><span>{formatDay(item.date)}</span><span>{item.correct} of {item.total}</span></li>)}
          </ul>
        </section>
      )}
    </>
  );
}
