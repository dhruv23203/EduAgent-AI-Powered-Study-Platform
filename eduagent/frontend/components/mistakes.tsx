import { formatDay, Mistake } from "@/lib/api";

export function Mistakes({ items }: { items: Mistake[] }) {
  return (
    <div className="grid gap-3">
      {items.map((item) => (
        <details key={item.question} className="card group p-4">
          <summary className="cursor-pointer list-none">
            <span className="text-sm text-soft">{item.topic} · {formatDay(item.date)}</span>
            <span className="mt-1 block whitespace-pre-line break-words font-medium">{item.question}</span>
            <span className="mt-1.5 block text-sm font-semibold text-fern group-open:hidden">Show answer</span>
          </summary>
          <p className="mt-3 break-words"><span className="text-soft">You chose:</span> {item.selected_text}</p>
          <p className="mt-1 break-words font-medium text-fern">Correct: {item.correct_text}</p>
          <p className="mt-2 text-soft">{item.explanation}</p>
        </details>
      ))}
    </div>
  );
}
