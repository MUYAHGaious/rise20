import type { Metadata } from "next";
import Link from "next/link";
import { AuthFrame } from "@/components/auth/AuthFrame";
import { buttonPrimary, inputClass, labelClass } from "@/components/ui/layout";

export const metadata: Metadata = { title: "Sign in" };

export default function SignInPage() {
  return (
    <AuthFrame
      title="Sign in"
      intro="Use your email or username."
      panelTitle="Welcome back."
      panelText="Your board, your journey and your messages are where you left them."
      footer={
        <>
          New here?{" "}
          <Link href="/prototype/register" className="font-semibold text-accent underline-offset-4 hover:underline">
            Create an account
          </Link>
        </>
      }
    >
      <form action="/prototype/home" className="grid gap-4">
        <div>
          <label htmlFor="identifier" className={labelClass}>Email or username</label>
          <input id="identifier" name="identifier" required autoComplete="username" className={inputClass} />
        </div>
        <div>
          <div className="flex items-baseline justify-between">
            <label htmlFor="password" className={labelClass}>Password</label>
            <Link href="/prototype/sign-in" className="text-sm text-accent underline-offset-4 hover:underline">
              Forgot password?
            </Link>
          </div>
          <input id="password" name="password" type="password" required autoComplete="current-password" className={inputClass} />
        </div>
        <button type="submit" className={buttonPrimary}>Sign in</button>
      </form>
    </AuthFrame>
  );
}
