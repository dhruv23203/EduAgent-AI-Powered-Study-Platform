"use client";

import { FileText, UploadCloud, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import { useApp } from "@/components/app-context";
import { ErrorNote, PageTitle } from "@/components/ui";
import { api, errorText, Plan } from "@/lib/api";

const iso = (offset: number) => {
  const date = new Date();
  date.setDate(date.getDate() + offset);
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
};

export default function SetupPage() {
  const router = useRouter();
  const { choosePlan, refresh } = useApp();
  const [syllabus, setSyllabus] = useState<File | null>(null);
  const [notes, setNotes] = useState<File | null>(null);
  const [hours, setHours] = useState(3);
  const [range, setRange] = useState<{ min: string; max: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [created, setCreated] = useState<Plan | null>(null);

  useEffect(() => setRange({ min: iso(1), max: iso(365) }), []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    if (syllabus) form.set("syllabus", syllabus);
    if (notes) form.set("notes", notes);
    if (!syllabus && !notes && !String(form.get("subject")).trim() && !String(form.get("topics_text")).trim()) {
      setError("Add a course name, a syllabus, or a list of topics.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const plan = await api.createPlan(form);
      choosePlan(plan.id);
      await refresh();
      if (plan.warning) setCreated(plan);
      else router.push("/dashboard/");
    } catch (exc) {
      setError(errorText(exc));
    } finally {
      setBusy(false);
    }
  }

  if (created) {
    return (
      <div className="mx-auto max-w-2xl">
        <PageTitle title="Your plan is ready">{created.warning}</PageTitle>
        <ol className="card divide-y divide-line px-5">{created.topics.map((topic) => <li key={topic} className="break-words py-3">{topic}</li>)}</ol>
        <button type="button" className="btn-primary mt-5 w-full sm:w-auto" onClick={() => router.push("/dashboard/")}>Looks right, open my plan</button>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl">
      <PageTitle title="New study plan">Give us what you have. A syllabus gives the most accurate plan.</PageTitle>
      <form onSubmit={submit} className="grid gap-6">
        <div>
          <label className="label" htmlFor="subject">Course or exam</label>
          <input id="subject" name="subject" className="field" maxLength={80} placeholder="Class 12 Biology, DBMS, JEE Main" autoComplete="off" />
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Picker label="Syllabus" file={syllabus} onChange={setSyllabus} />
          <Picker label="Notes (optional)" file={notes} onChange={setNotes} />
        </div>
        <div>
          <label className="label" htmlFor="topics_text">Or paste your topics, one per line</label>
          <textarea id="topics_text" name="topics_text" rows={4} className="field" placeholder={"Unit 1: Cell structure\nUnit 2: Genetics, inheritance, mutations"} />
        </div>
        <div className="grid gap-6 sm:grid-cols-2">
          <div>
            <label className="label" htmlFor="exam_date">Exam date</label>
            <input id="exam_date" name="exam_date" type="date" required min={range?.min} max={range?.max} className="field" />
          </div>
          <div>
            <label className="label" htmlFor="daily_hours">Study time: {hours} {hours === 1 ? "hour" : "hours"} a day</label>
            <input id="daily_hours" name="daily_hours" type="range" min={1} max={12} value={hours} onChange={(event) => setHours(Number(event.target.value))} className="h-12 w-full accent-fern" />
          </div>
        </div>
        {error && <ErrorNote>{error}</ErrorNote>}
        <button className="btn-primary" disabled={busy}>{busy ? "Reading your syllabus" : "Create my plan"}</button>
      </form>
    </div>
  );
}

function Picker({ label, file, onChange }: { label: string; file: File | null; onChange: (file: File | null) => void }) {
  return (
    <div>
      <span className="label">{label}</span>
      {file ? (
        <div className="flex min-h-24 items-center gap-3 rounded-xl border border-fern bg-fern/5 pl-4">
          <FileText className="h-6 w-6 shrink-0 text-fern" aria-hidden /><span className="min-w-0 flex-1 break-words">{file.name}</span>
          <button type="button" aria-label={`Remove ${file.name}`} className="grid h-12 w-12 shrink-0 place-items-center" onClick={() => onChange(null)}><X className="h-5 w-5" aria-hidden /></button>
        </div>
      ) : (
        <label className="flex min-h-24 cursor-pointer flex-col items-center justify-center gap-1 rounded-xl border-2 border-dashed border-line bg-card p-3 text-center focus-within:border-fern hover:border-fern">
          <UploadCloud className="h-6 w-6 text-fern" aria-hidden /><span className="font-medium">PDF, text or photo</span>
          <input type="file" aria-label={label} className="sr-only" accept="application/pdf,text/plain,.md,image/png,image/jpeg,image/webp" onChange={(event) => onChange(event.target.files?.[0] ?? null)} />
        </label>
      )}
    </div>
  );
}
