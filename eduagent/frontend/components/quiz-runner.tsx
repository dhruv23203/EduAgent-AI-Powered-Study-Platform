"use client";

import { ArrowRight, Check, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, errorText, Letter, Quiz } from "@/lib/api";
import { Bar, ErrorNote } from "./ui";

/** One question at a time. The server reveals an answer only after the learner commits. */
export function QuizRunner({ quiz: initial, children }: { quiz: Quiz; children: (quiz: Quiz) => React.ReactNode }) {
  const [quiz, setQuiz] = useState(initial);
  const firstOpen = initial.questions.findIndex((question) => !question.selected);
  const [index, setIndex] = useState(firstOpen === -1 ? 0 : firstOpen);
  const [finished, setFinished] = useState(!!initial.result);
  const [choice, setChoice] = useState<Letter | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  const moved = useRef(false);

  useEffect(() => {
    if (moved.current) {
      window.scrollTo({ top: 0 });
      heading.current?.focus({ preventScroll: true });
    }
  }, [index]);

  if (finished) return <>{children(quiz)}</>;

  const question = quiz.questions[index];
  const locked = !!question.selected;
  const answered = quiz.questions.filter((item) => item.selected).length;

  async function commit() {
    if (!choice) return;
    setSaving(true);
    setError("");
    try {
      setQuiz(await api.answer(quiz.id, question.id, choice));
    } catch (exc) {
      setError(errorText(exc));
    } finally {
      setSaving(false);
    }
  }

  function advance() {
    if (quiz.result) return setFinished(true);
    moved.current = true;
    setChoice(null);
    setIndex(quiz.questions.findIndex((item) => !item.selected));
  }

  return (
    <div className="mx-auto max-w-2xl">
      <div className="flex justify-between gap-4 text-sm text-soft">
        <span className="min-w-0 truncate">{question.topic}</span>
        <span className="shrink-0">Question {index + 1} of {quiz.questions.length} · {question.difficulty}</span>
      </div>
      <div className="mt-2"><Bar value={(100 * answered) / quiz.questions.length} label="Questions answered" /></div>

      <h1 ref={heading} tabIndex={-1} className="mt-6 whitespace-pre-line break-words text-xl leading-snug outline-none sm:text-2xl">{question.question}</h1>

      <div role="radiogroup" aria-label="Answers" className="mt-5 grid gap-2.5">
        {(["A", "B", "C", "D"] as const).map((letter) => {
          const picked = (question.selected ?? choice) === letter;
          const right = locked && question.correct_answer === letter;
          const wrong = locked && picked && !right;
          const look = right ? "border-fern bg-fern/10" : wrong ? "border-brick bg-brick/10" : picked ? "border-fern bg-fern/5" : "border-line bg-card";
          return (
            <button
              key={letter}
              type="button"
              role="radio"
              aria-checked={picked}
              disabled={locked || saving}
              onClick={() => setChoice(letter)}
              className={`flex min-h-14 w-full items-center gap-3 rounded-xl border-2 px-3.5 py-3 text-left transition-colors ${look} ${locked ? "" : "hover:border-fern/60"}`}
            >
              <span className={`grid h-7 w-7 shrink-0 place-items-center rounded-lg text-sm font-semibold ${right ? "bg-fern text-on-fern" : wrong ? "bg-brick text-card" : "bg-sunk"}`}>
                {right ? <Check className="h-4 w-4" aria-hidden /> : wrong ? <X className="h-4 w-4" aria-hidden /> : letter}
              </span>
              <span className="min-w-0 whitespace-pre-line break-words">{question.options[letter]}</span>
              {right && <span className="sr-only">Correct answer</span>}
              {wrong && <span className="sr-only">Your answer, incorrect</span>}
            </button>
          );
        })}
      </div>

      <div aria-live="polite">
        {locked && (
          <div className="mt-4 rounded-xl bg-sunk p-4">
            <p className={`font-semibold ${question.selected === question.correct_answer ? "text-fern" : "text-brick"}`}>{question.selected === question.correct_answer ? "Correct" : "Not quite. This one will come back in Revise."}</p>
            <p className="mt-1">{question.explanation}</p>
          </div>
        )}
      </div>
      {error && <div className="mt-4"><ErrorNote>{error}</ErrorNote></div>}

      <div className="sticky bottom-16 z-10 -mx-4 mt-5 bg-page px-4 py-3 lg:static lg:mx-0 lg:px-0">
        {locked ? (
          <button type="button" className="btn-primary w-full" onClick={advance}>{quiz.result ? "See result" : "Next question"} <ArrowRight className="h-4 w-4" aria-hidden /></button>
        ) : (
          <button type="button" className="btn-primary w-full" disabled={!choice || saving} onClick={commit}>{saving ? "Checking" : "Check answer"}</button>
        )}
      </div>
    </div>
  );
}

export function QuizReview({ quiz }: { quiz: Quiz }) {
  const wrong = quiz.questions.filter((question) => question.selected !== question.correct_answer);
  if (!wrong.length) return null;
  return (
    <section className="mt-8">
      <h2 className="text-xl">What to fix</h2>
      <div className="mt-3 grid gap-3">
        {wrong.map((question) => (
          <article key={question.id} className="card p-4">
            <p className="whitespace-pre-line break-words font-medium">{question.question}</p>
            <p className="mt-2 break-words text-fern">{question.options[question.correct_answer!]}</p>
            <p className="mt-1 text-soft">{question.explanation}</p>
          </article>
        ))}
      </div>
    </section>
  );
}
