import type { Metadata } from "next";

export const metadata: Metadata = { title: "My plans", robots: { index: false } };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
