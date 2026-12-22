import type { Metadata } from "next";
import { Logo } from "@/components/ui";

export const metadata: Metadata = { title: "Privacy" };

const SECTIONS = [
  ["What we store", "Your name and email, a scrambled (hashed) password, the text of files you upload, your study plans, quiz answers, progress and chats. The original files are not kept, only their text."],
  ["What it is used for", "Building your plan, writing quizzes, choosing what you should revise, and answering your questions."],
  ["Who else sees it", "To write plans, quizzes and answers, the relevant text and photos are sent to Groq, our AI provider. If you sign in with Google, Google confirms your email to us. If you reset your password, Resend delivers the email. We do not sell your data or show ads."],
  ["Cookies", "One sign-in cookie that keeps you logged in. There are no tracking cookies. Your theme and selected plan are remembered in your browser."],
  ["Deleting your data", "Open Account and choose Delete account. Your plans, uploads, quizzes and chats are erased from the database straight away. Cached AI responses expire within 7 days, and backups kept by the hosting provider expire on its schedule."],
];

export default function PrivacyPage() {
  return (
    <main className="mx-auto max-w-2xl px-5 pb-16 pt-6">
      <Logo />
      <h1 className="mt-8 text-4xl">Privacy</h1>
      {SECTIONS.map(([title, body]) => (
        <section key={title} className="mt-7">
          <h2 className="text-xl">{title}</h2>
          <p className="mt-2 text-soft">{body}</p>
        </section>
      ))}
    </main>
  );
}
