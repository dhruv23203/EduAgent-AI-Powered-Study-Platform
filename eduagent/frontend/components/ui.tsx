import { CircleAlert, Loader2 } from "lucide-react";
import Image from "next/image";
import Link from "next/link";

export function Logo({ href = "/" }: { href?: string }) {
  return (
    <Link href={href} className="inline-flex min-h-11 items-center gap-2.5 font-display text-lg font-semibold tracking-tight">
      <Image src="/icon-192.png" alt="" width={32} height={32} unoptimized className="rounded-lg" />
      EduAgent
    </Link>
  );
}

export function Spinner({ label }: { label: string }) {
  return (
    <div role="status" className="flex items-center gap-3 py-10 text-soft">
      <Loader2 className="h-5 w-5 animate-spin text-fern" aria-hidden /> {label}
    </div>
  );
}

export function ErrorNote({ children, onRetry }: { children: React.ReactNode; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-3 rounded-xl border border-brick/30 bg-brick/10 px-4 py-3 text-[15px]">
      <CircleAlert className="h-5 w-5 shrink-0 text-brick" aria-hidden />
      <span className="min-w-0 flex-1 basis-48">{children}</span>
      {onRetry && (
        <button type="button" onClick={onRetry} className="btn-quiet">
          Try again
        </button>
      )}
    </div>
  );
}

export function PageTitle({ title, children }: { title: string; children?: React.ReactNode }) {
  return (
    <header className="mb-6">
      <h1 className="text-[1.75rem] leading-tight sm:text-4xl">{title}</h1>
      {children && <p className="mt-2 max-w-2xl text-soft">{children}</p>}
    </header>
  );
}

export function Bar({ value, tone = "fern", label }: { value: number; tone?: "fern" | "marigold" | "brick"; label: string }) {
  const colour = { fern: "bg-fern", marigold: "bg-marigold", brick: "bg-brick" }[tone];
  return (
    <div role="progressbar" aria-label={label} aria-valuenow={Math.round(value)} aria-valuemin={0} aria-valuemax={100} className="h-2 overflow-hidden rounded-full bg-sunk">
      <div className={`h-full rounded-full transition-[width] duration-500 ${colour}`} style={{ width: `${Math.max(0, Math.min(100, value))}%` }} />
    </div>
  );
}
