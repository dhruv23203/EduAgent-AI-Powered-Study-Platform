import Link from "next/link";
import { DayStrip, StripDay } from "@/components/day-strip";
import { SampleQuestion } from "@/components/sample-question";
import { Logo } from "@/components/ui";

const EXAMPLE: StripDay[] = Array.from({ length: 42 }, (_, index) => ({
  date: `example-${index}`,
  kind: index >= 35 ? "final" : index % 7 === 6 ? "review" : "learn",
  state: index < 13 ? (index === 8 ? "missed" : "done") : index === 13 ? "today" : "ahead",
  label: `Day ${index + 1}`,
}));

const STEPS = [
  ["Upload your syllabus", "A PDF, a photo of the page, or pasted topics. Every topic gets a slot before your exam, and heavier topics get more time."],
  ["Study, then prove it", "Each day has its concepts, its practice and short quizzes on that topic. A second AI model solves the questions before you see them, and disputed ones are thrown out."],
  ["Miss it once, see it again", "Wrong answers return after 1, 3, 7, 16 and 35 days, until you know them. If you miss a few days, one tap spreads the rest over the time you have left."],
];

export default function HomePage() {
  return (
    <div className="mx-auto max-w-6xl px-5 sm:px-8">
      <header className="flex items-center justify-between py-4">
        <Logo />
        <Link href="/login/" className="btn-quiet">Sign in</Link>
      </header>

      <main>
        <section className="grid gap-10 pb-16 pt-10 lg:grid-cols-[1.15fr_1fr] lg:items-center lg:gap-14 lg:pt-16">
          <div className="min-w-0">
            <h1 className="text-[2.5rem] leading-[1.05] sm:text-6xl">Your syllabus, planned to exam day.</h1>
            <p className="mt-5 max-w-xl text-lg text-soft">EduAgent turns your syllabus into a daily plan, quizzes you on each topic, and brings back what you got wrong until it sticks.</p>
            <Link href="/login/?mode=signup" className="btn-primary mt-7 px-6 text-base">Make my plan</Link>
            <div className="mt-10"><DayStrip days={EXAMPLE} exam="in 28 days" /></div>
          </div>
          <SampleQuestion />
        </section>

        <section className="border-t border-line py-14">
          <h2 className="text-3xl">How it works</h2>
          <ol className="mt-8 grid gap-8 md:grid-cols-3">
            {STEPS.map(([title, body]) => <li key={title}><h3 className="text-xl">{title}</h3><p className="mt-2 text-soft">{body}</p></li>)}
          </ol>
        </section>

        <section className="grid gap-6 border-t border-line py-14 md:grid-cols-2">
          <div><h2 className="text-2xl">Stuck at 11 pm?</h2><p className="mt-2 text-soft">Ask the tutor. Attach a photo of the problem and get a step-by-step answer that uses your own notes when they match.</p></div>
          <div><h2 className="text-2xl">Your notes stay yours</h2><p className="mt-2 text-soft">No ads, no tracking cookies, and one button deletes your account and everything in it. <Link href="/privacy/" className="font-semibold text-fern underline">Read what we store</Link>.</p></div>
        </section>
      </main>
      <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-line py-6 text-sm text-soft"><span>EduAgent</span><Link href="/privacy/" className="min-h-11 content-center">Privacy</Link></footer>
    </div>
  );
}
