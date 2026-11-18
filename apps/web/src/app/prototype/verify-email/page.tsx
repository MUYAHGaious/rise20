import type { Metadata } from "next";
import Link from "next/link";
import { AuthFrame } from "@/components/auth/AuthFrame";
import { Emblem } from "@/components/brand/Emblem";
import { buttonPrimary, buttonSecondary } from "@/components/ui/layout";

export const metadata: Metadata = { title: "Email confirmed" };

export default function VerifyEmailPage() {
  return (
    <AuthFrame
      title="Email confirmed"
      intro="Your account is ready."
      panelTitle="You’re in."
      panelText="Sign in to see your dashboard and your journey."
      footer={
        <>
          Link expired?{" "}
          <Link href="/prototype/forgot-password" className="font-semibold text-accent underline-offset-4 hover:underline">
            Send a new one
          </Link>
        </>
      }
    >
      <div className="flex flex-col items-center gap-4 rounded-2xl bg-ink p-6 text-center">
        <Emblem name="confirmed" size={72} />
        <p className="text-muted">Thanks for confirming your address. You can sign in now.</p>
        <div className="flex w-full flex-col gap-3">
          <Link href="/prototype/sign-in" className={buttonPrimary}>
            Sign in
          </Link>
          <Link href="/prototype" className={buttonSecondary}>
            Back to welcome
          </Link>
        </div>
      </div>
    </AuthFrame>
  );
}
