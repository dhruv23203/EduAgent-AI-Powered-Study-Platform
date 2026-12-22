"use client";

import { Flag } from "lucide-react";
import { useEffect, useRef } from "react";

export type StripDay = { date: string; kind: "learn" | "review" | "final"; state: "done" | "missed" | "today" | "ahead"; label: string };

const LOOK = {
  done: "h-9 bg-fern",
  missed: "h-4 bg-brick/50",
  today: "h-12 bg-marigold",
  ahead: "h-6 bg-fern/25",
};

/** The whole run-up to the exam, one mark per day. */
export function DayStrip({ days, exam }: { days: StripDay[]; exam: string }) {
  const box = useRef<HTMLDivElement>(null);
  const current = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    if (box.current && current.current) box.current.scrollLeft = current.current.offsetLeft - box.current.clientWidth / 3;
  }, [days]);

  const done = days.filter((item) => item.state === "done").length;
  return (
    <figure>
      <div ref={box} className="relative overflow-x-auto pb-1 [scrollbar-width:none]" role="img" aria-label={`${done} of ${days.length} days done. Exam on ${exam}.`}>
        <div className="flex h-12 min-w-full items-end gap-[2px] sm:gap-[3px]">
          {days.map((item) => (
            <span
              key={item.date}
              ref={item.state === "today" ? current : undefined}
              title={item.label}
              className={`min-w-[4px] max-w-4 flex-1 rounded-sm ${LOOK[item.state]} ${item.state === "ahead" && item.kind !== "learn" ? "!bg-marigold/40" : ""}`}
            />
          ))}
          <Flag className="ml-1 h-6 w-6 shrink-0 self-end text-brick" aria-hidden />
        </div>
      </div>
      <figcaption className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-soft">
        <Key colour="bg-fern">Done</Key>
        <Key colour="bg-marigold">Today</Key>
        <Key colour="bg-fern/25">To learn</Key>
        <Key colour="bg-marigold/40">Revision</Key>
        <span>Exam {exam}</span>
      </figcaption>
    </figure>
  );
}

function Key({ colour, children }: { colour: string; children: React.ReactNode }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className={`h-2.5 w-2.5 rounded-sm ${colour}`} />
      {children}
    </span>
  );
}
