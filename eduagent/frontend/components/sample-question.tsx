"use client";

import { useState } from "react";

const OPTIONS = ["It doubles", "It stays the same", "It becomes four times as large", "It halves"];
const RIGHT = 2;

export function SampleQuestion() {
  const [choice, setChoice] = useState<number | null>(null);
  return (
    <div className="card p-5 sm:p-6">
      <p className="text-sm text-soft">Physics · Work and energy</p>
      <p className="mt-2 font-display text-xl font-semibold leading-snug">A cyclist doubles their speed. What happens to their kinetic energy?</p>
      <div className="mt-4 grid gap-2">
        {OPTIONS.map((option, index) => {
          const look = choice === null ? "border-line hover:border-fern" : index === RIGHT ? "border-fern bg-fern/10" : index === choice ? "border-brick bg-brick/10" : "border-line";
          return <button key={option} type="button" disabled={choice !== null} onClick={() => setChoice(index)} className={`min-h-12 rounded-xl border-2 px-4 py-2 text-left ${look}`}>{option}</button>;
        })}
      </div>
      <p aria-live="polite" className="mt-3 min-h-12 text-[15px]">
        {choice === null ? <span className="text-soft">Try it. Pick an answer.</span> : <><b className={choice === RIGHT ? "text-fern" : "text-brick"}>{choice === RIGHT ? "Correct." : "Not quite."}</b> Kinetic energy is ½mv², so doubling v multiplies it by 2², which is 4.</>}
      </p>
    </div>
  );
}
