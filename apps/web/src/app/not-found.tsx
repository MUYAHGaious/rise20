import Link from "next/link";
import { BoardArt } from "@/components/brand/BoardArt";
import { Logo } from "@/components/brand/Logo";

export default function NotFound() {
  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-xl flex-col px-5 py-6">
      <Logo size={38} />
      <section className="my-auto text-center">
        <div className="mx-auto w-full max-w-64 bg-navy p-6"><BoardArt className="w-full" /></div>
        <h1 className="mt-6 font-display text-3xl font-bold tracking-tight">This page doesn’t exist</h1>
        <p className="mx-auto mt-2 max-w-sm text-muted">The link may be old, or the address may have a typo.</p>
        <Link href="/home" className="mt-6 inline-flex min-h-12 items-center justify-center rounded-full bg-navy px-7 font-semibold text-white hover:bg-navy-2">
          Go to Home
        </Link>
      </section>
    </main>
  );
}
