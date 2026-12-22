"use client";

import { useState } from "react";
import { useApp, usePlan } from "@/components/app-context";
import { QuizReview, QuizRunner } from "@/components/quiz-runner";
import { ErrorNote, PageTitle, Spinner } from "@/components/ui";
import { api, errorText, Quiz } from "@/lib/api";
import Link from "next/link";

export default function QuizPage() {
  const plan = usePlan();
  const { user, refresh } = useApp();
  const [topic, setTopic] = useState("");
  const [quiz, setQuiz] = useState<Quiz | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function start() {
    setLoading(true);
    setError("");
    setQuiz(null);
    try {
      setQuiz(await api.startQuiz(plan.id, "daily", topic));
    } catch (exc) {
      setError(errorText(exc));
    } finally {
      setLoading(false);
      refresh();
    }
  }

  if (loading) return <div className="mx-auto max-w-2xl"><Spinner label="Writing your questions and checking every answer" /></div>;
  if (quiz) {
    return (
      <QuizRunner key={quiz.id} quiz={quiz}>
        {(done) => (
          <div className="mx-auto max-w-2xl">
            <p className="text-soft">{done.topic}</p>
            <h1 className="mt-1 text-5xl">{done.result!.correct} of {done.result!.total}</h1>
            <p className="mt-3 text-lg">{done.result!.score >= 80 ? "Strong work. The next quiz on this topic will be harder if you keep this up." : done.result!.score >= 50 ? "Getting there. Read the explanations below, then try again." : "This topic needs another read. Your missed questions come back tomorrow."}</p>
            <p className="mt-1 font-semibold text-marigold-ink">+{done.result!.coins_earned} coins</p>
            <div className="mt-6 flex flex-wrap gap-2">
              <button type="button" className="btn-primary" onClick={start}>Another quiz</button>
              <Link href="/dashboard/" className="btn-quiet">Back to today</Link>
            </div>
            <QuizReview quiz={done} />
          </div>
        )}
      </QuizRunner>
    );
  }

  return (
    <div className="mx-auto max-w-2xl">
      <PageTitle title="Take a quiz">Five questions, matched to how you have been doing. An unfinished quiz picks up where you left it.</PageTitle>
      {error && <div className="mb-4"><ErrorNote>{error}</ErrorNote></div>}
      <div className="card p-5">
        <label className="label" htmlFor="topic">Topic</label>
        <select id="topic" className="field" value={topic} onChange={(event) => setTopic(event.target.value)}>
          <option value="">Today&apos;s topic</option>
          {plan.topics.map((name) => <option key={name}>{name}</option>)}
        </select>
        <button type="button" className="btn-primary mt-4 w-full" onClick={start}>Start quiz</button>
      </div>
      <p className="mt-3 text-sm text-soft">{user.ai.limit - user.ai.used} of {user.ai.limit} AI requests left today.</p>
    </div>
  );
}
