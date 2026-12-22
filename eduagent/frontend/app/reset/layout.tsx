import type { Metadata } from "next";
import { Logo } from "@/components/ui";

export const metadata: Metadata = { title: "Reset password", robots: { index: false } };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <main className="mx-auto min-h-dvh max-w-md px-5 pb-12 pt-6 sm:pt-14">
      <Logo />
      {children}
    </main>
  );
}
