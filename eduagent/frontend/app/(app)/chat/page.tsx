"use client";

import { History, Loader2, Paperclip, Plus, SendHorizontal, Trash2, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useApp } from "@/components/app-context";
import { Markdown } from "@/components/markdown";
import { ErrorNote } from "@/components/ui";
import { api, errorText, Message, Mode, Thread } from "@/lib/api";

const STARTERS: Record<Mode, string[]> = {
  academic: ["Explain today's topic simply", "Give me a worked example", "What do examiners usually ask about this?"],
  coach: ["I keep putting off studying", "I'm behind on my plan", "I get nervous before exams"],
};

export default function ChatPage() {
  const { plan, refresh } = useApp();
  const [mode, setMode] = useState<Mode>("academic");
  const [threads, setThreads] = useState<Thread[]>([]);
  const [thread, setThread] = useState<Thread | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [text, setText] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [error, setError] = useState("");
  const end = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    api.threads().then(setThreads).catch(() => {});
  }, []);
  useEffect(() => {
    if (messages.length) end.current?.scrollIntoView({ block: "end" });
  }, [messages, busy]);
  useEffect(() => {
    if (!box.current) return;
    box.current.style.height = "auto";
    box.current.style.height = `${Math.min(box.current.scrollHeight, 160)}px`;
  }, [text]);

  function reset(next: Mode = mode) {
    setMode(next);
    setThread(null);
    setMessages([]);
    setFiles([]);
    setError("");
    setShowHistory(false);
  }

  async function open(item: Thread) {
    setShowHistory(false);
    setError("");
    try {
      const full = await api.thread(item.id);
      setThread(item);
      setMode(item.mode);
      setMessages(full.messages);
    } catch (exc) {
      setError(errorText(exc));
    }
  }

  async function remove(item: Thread) {
    if (!window.confirm(`Delete "${item.title}"?`)) return;
    try {
      await api.deleteThread(item.id);
      setThreads((rows) => rows.filter((row) => row.id !== item.id));
      if (thread?.id === item.id) reset();
    } catch (exc) {
      setError(errorText(exc));
    }
  }

  async function send(content = text.trim()) {
    if (busy || (!content && !files.length)) return;
    const form = new FormData();
    form.append("message", content);
    form.append("mode", mode);
    if (thread) form.append("thread_id", thread.id);
    if (plan) form.append("plan_id", String(plan.id));
    files.forEach((file) => form.append("files", file));
    const pending: Message = { id: "pending", role: "user", content: content || "Please explain what is in the attached file.", attachments: files.map((file) => file.name) };
    const before = { messages, files };
    setMessages([...messages, pending]);
    setText("");
    setFiles([]);
    setBusy(true);
    setError("");
    try {
      const result = await api.send(form);
      setThread(result.thread);
      setMessages([...before.messages, ...result.messages]);
      setThreads((rows) => [result.thread, ...rows.filter((row) => row.id !== result.thread.id)]);
    } catch (exc) {
      // Give the learner their words back instead of losing them.
      setMessages(before.messages);
      setFiles(before.files);
      setText(content);
      setError(errorText(exc));
    } finally {
      setBusy(false);
      refresh();
    }
  }

  const list = (
    <div className="flex h-full flex-col">
      <button type="button" className="btn-primary m-3" onClick={() => reset()}><Plus className="h-4 w-4" aria-hidden /> New chat</button>
      <ul className="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
        {threads.map((item) => (
          <li key={item.id} className={`flex items-center rounded-xl ${thread?.id === item.id ? "bg-sunk" : "hover:bg-sunk"}`}>
            <button type="button" onClick={() => open(item)} className="min-h-12 min-w-0 flex-1 px-3 text-left"><span className="block truncate">{item.title}</span><span className="text-xs text-soft">{item.mode === "academic" ? "Tutor" : "Coach"}</span></button>
            <button type="button" onClick={() => remove(item)} aria-label={`Delete ${item.title}`} className="grid h-11 w-11 shrink-0 place-items-center text-soft hover:text-brick"><Trash2 className="h-4 w-4" aria-hidden /></button>
          </li>
        ))}
        {!threads.length && <li className="px-3 py-2 text-soft">Your chats are saved here.</li>}
      </ul>
    </div>
  );

  return (
    <div className="flex h-[calc(100dvh-3.5rem-4rem-env(safe-area-inset-bottom)-1px)] lg:h-dvh">
      <aside className="hidden w-64 shrink-0 border-r border-line xl:block">{list}</aside>
      {showHistory && <div className="fixed inset-0 z-30 bg-page xl:hidden"><div className="flex justify-end p-2"><button type="button" aria-label="Close chat history" className="grid h-11 w-11 place-items-center" onClick={() => setShowHistory(false)}><X aria-hidden /></button></div><div className="h-[calc(100%-4rem)]">{list}</div></div>}

      <section className="flex min-w-0 flex-1 flex-col">
        <div className="flex items-center gap-2 border-b border-line px-4 py-2">
          <div role="group" aria-label="Who to talk to" className="flex rounded-xl bg-sunk p-1">
            {(["academic", "coach"] as const).map((item) => <button key={item} type="button" aria-pressed={mode === item} disabled={busy} onClick={() => mode !== item && reset(item)} className={`min-h-9 rounded-lg px-4 font-medium ${mode === item ? "bg-card shadow-sm" : "text-soft"}`}>{item === "academic" ? "Tutor" : "Coach"}</button>)}
          </div>
          <span className="flex-1" />
          <button type="button" aria-label="Chat history" className="grid h-11 w-11 place-items-center xl:hidden" onClick={() => setShowHistory(true)}><History className="h-5 w-5" aria-hidden /></button>
          <button type="button" aria-label="New chat" className="grid h-11 w-11 place-items-center xl:hidden" onClick={() => reset()}><Plus className="h-5 w-5" aria-hidden /></button>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto px-4 py-5" aria-live="polite">
          <div className="mx-auto max-w-3xl">
            {!messages.length && (
              <div className="pt-6 sm:pt-16">
                <h1 className="text-2xl sm:text-3xl">{mode === "academic" ? "What are you stuck on?" : "How is studying going?"}</h1>
                <p className="mt-2 text-soft">{mode === "academic" ? "Ask a question, or attach a photo, PDF or code. Answers use your own notes when they match." : "Talk through stress, motivation or a plan that slipped."}</p>
                <div className="mt-5 flex flex-wrap gap-2">{STARTERS[mode].map((item) => <button key={item} type="button" className="btn-quiet text-left" onClick={() => send(item)}>{item}</button>)}</div>
              </div>
            )}
            <div className="grid gap-5">
              {messages.map((message) =>
                message.role === "user" ? (
                  <div key={message.id} className="ml-auto max-w-[85%] rounded-2xl rounded-br-md bg-fern px-4 py-2.5 text-on-fern">
                    {message.attachments.length > 0 && <p className="mb-1 break-words text-sm opacity-80">{message.attachments.join(", ")}</p>}
                    <p className="whitespace-pre-wrap break-words">{message.content}</p>
                  </div>
                ) : (
                  <Markdown key={message.id}>{message.content}</Markdown>
                ),
              )}
              {busy && <p role="status" className="flex items-center gap-2 text-soft"><Loader2 className="h-4 w-4 animate-spin" aria-hidden /> Thinking</p>}
            </div>
            <div ref={end} />
          </div>
        </div>

        <form className="border-t border-line px-3 py-2.5" onSubmit={(event) => { event.preventDefault(); send(); }}>
          <div className="mx-auto max-w-3xl">
            {error && <div className="mb-2"><ErrorNote>{error}</ErrorNote></div>}
            {files.length > 0 && (
              <ul className="mb-2 flex flex-wrap gap-2">
                {files.map((file, index) => <li key={index} className="flex max-w-full items-center rounded-lg bg-sunk pl-3 text-sm"><span className="truncate">{file.name}</span><button type="button" aria-label={`Remove ${file.name}`} className="grid h-9 w-9 shrink-0 place-items-center" onClick={() => setFiles(files.filter((_, i) => i !== index))}><X className="h-4 w-4" aria-hidden /></button></li>)}
              </ul>
            )}
            <div className="flex items-end gap-1 rounded-2xl border border-line bg-card p-1 focus-within:border-fern">
              <label className="grid h-11 w-11 shrink-0 cursor-pointer place-items-center rounded-xl hover:bg-sunk">
                <Paperclip className="h-5 w-5" aria-hidden /><span className="sr-only">Attach up to 3 files</span>
                <input type="file" multiple className="sr-only" accept="image/png,image/jpeg,image/webp,application/pdf,text/*,.md,.py,.java,.c,.cpp,.js,.ts,.csv" onChange={(event) => { setFiles([...files, ...Array.from(event.target.files ?? [])].slice(0, 3)); event.target.value = ""; }} />
              </label>
              <textarea ref={box} rows={1} value={text} maxLength={8000} aria-label="Message" placeholder={mode === "academic" ? "Ask your tutor" : "Tell your coach"} onChange={(event) => setText(event.target.value)}
                onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing && matchMedia("(hover: hover)").matches) { event.preventDefault(); send(); } }}
                className="min-h-11 min-w-0 flex-1 resize-none bg-transparent py-2.5 outline-none placeholder:text-soft/70" />
              <button type="submit" aria-label="Send" disabled={busy || (!text.trim() && !files.length)} className="btn-primary w-11 shrink-0 px-0"><SendHorizontal className="h-5 w-5" aria-hidden /></button>
            </div>
            <p className="mt-1.5 text-center text-xs text-soft">AI can be wrong. Check important answers with your textbook.</p>
          </div>
        </form>
      </section>
    </div>
  );
}
