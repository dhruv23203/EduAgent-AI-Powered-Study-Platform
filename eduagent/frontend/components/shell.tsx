"use client";

import { BarChart3, CalendarCheck2, CircleUserRound, Library, ListChecks, MessageCircle, Repeat2 } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useApp } from "./app-context";
import { Logo } from "./ui";

const TABS = [
  { href: "/dashboard/", label: "Today", icon: CalendarCheck2 },
  { href: "/quiz/", label: "Quiz", icon: ListChecks },
  { href: "/revision/", label: "Revise", icon: Repeat2 },
  { href: "/progress/", label: "Progress", icon: BarChart3 },
  { href: "/chat/", label: "Chat", icon: MessageCircle },
];

export function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname().replace(/\/?$/, "/");
  const { user, plan } = useApp();
  const chat = path === "/chat/";
  return (
    <div className="min-h-dvh lg:pl-64">
      <a href="#main" className="sr-only z-50 rounded-lg bg-card p-3 focus:not-sr-only focus:fixed focus:left-3 focus:top-3">
        Skip to content
      </a>

      <aside className="fixed inset-y-0 left-0 hidden w-64 flex-col border-r border-line bg-card p-4 lg:flex">
        <Logo href="/dashboard/" />
        {plan && (
          <Link href="/plans/" className="mt-5 rounded-xl bg-sunk p-3 hover:bg-line/60">
            <span className="block truncate font-semibold">{plan.title}</span>
            <span className="text-sm text-soft">{plan.status === "completed" ? "Exam finished" : `${plan.days_left} days to go`}</span>
          </Link>
        )}
        <nav aria-label="Main" className="mt-4 grid gap-1">
          {[...TABS, { href: "/plans/", label: "My plans", icon: Library }].map(({ href, label, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              aria-current={path === href ? "page" : undefined}
              className={`flex min-h-11 items-center gap-3 rounded-xl px-3 font-medium ${path === href ? "bg-fern text-on-fern" : "text-soft hover:bg-sunk hover:text-ink"}`}
            >
              <Icon className="h-5 w-5" aria-hidden /> {label}
            </Link>
          ))}
        </nav>
        <Link href="/account/" aria-current={path === "/account/" ? "page" : undefined} className="mt-auto flex min-h-12 items-center gap-3 rounded-xl px-3 hover:bg-sunk">
          <CircleUserRound className="h-6 w-6 shrink-0 text-soft" aria-hidden />
          <span className="min-w-0">
            <span className="block truncate font-semibold">{user.name}</span>
            <span className="block text-sm text-soft">{user.coins} coins</span>
          </span>
        </Link>
      </aside>

      <header className="sticky top-0 z-20 flex items-center gap-2 border-b border-line bg-page px-4 py-1.5 lg:hidden">
        <Link href="/plans/" className="flex min-h-11 min-w-0 flex-1 items-center gap-2 font-semibold">
          <Library className="h-5 w-5 shrink-0 text-fern" aria-hidden />
          <span className="truncate">{plan ? plan.title : "My plans"}</span>
        </Link>
        {plan?.status === "active" && <span className="shrink-0 rounded-full bg-sunk px-2.5 py-1 text-sm font-medium">{plan.days_left}d left</span>}
        <Link href="/account/" aria-label="Account" className="grid h-11 w-11 shrink-0 place-items-center">
          <CircleUserRound className="h-6 w-6" aria-hidden />
        </Link>
      </header>

      <main id="main" className={chat ? "" : "mx-auto max-w-5xl px-4 pb-28 pt-6 sm:px-6 lg:pb-12 lg:pt-10"}>
        {children}
      </main>

      <nav aria-label="Main" className="fixed inset-x-0 bottom-0 z-20 grid grid-cols-5 border-t border-line bg-card pb-[env(safe-area-inset-bottom)] lg:hidden">
        {TABS.map(({ href, label, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            aria-current={path === href ? "page" : undefined}
            className={`flex h-16 flex-col items-center justify-center gap-1 text-xs font-medium ${path === href ? "text-fern" : "text-soft"}`}
          >
            <span className={`rounded-full px-4 py-0.5 ${path === href ? "bg-fern/15" : ""}`}>
              <Icon className="h-5 w-5" aria-hidden />
            </span>
            {label}
          </Link>
        ))}
      </nav>
    </div>
  );
}
