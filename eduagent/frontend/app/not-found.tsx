import Link from "next/link";
import { Logo } from "@/components/ui";

export default function NotFound() {
  return (
    <main className="mx-auto max-w-md px-5 pt-6">
      <Logo />
      <h1 className="mt-8 text-3xl">This page does not exist</h1>
      <Link href="/dashboard/" className="btn-primary mt-5">Go to today&apos;s plan</Link>
    </main>
  );
}
