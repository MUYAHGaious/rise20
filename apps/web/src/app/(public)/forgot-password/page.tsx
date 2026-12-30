import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { AuthFrame } from "@/components/auth/AuthFrame";
import { ForgotPasswordForm } from "@/components/auth/AuthForms";
import { getOptionalMember } from "@/lib/api/server";

export const metadata: Metadata = { title: "Forgot password" };

export default async function ForgotPasswordPage() {
  if (await getOptionalMember()) redirect("/home");
  return (
    <AuthFrame
      title="Forgot your password?"
      intro="Enter your email and we’ll send you a link to choose a new one."
      panelTitle="We’ll get you back in."
      panelText="Reset links work once and expire after 30 minutes."
      footer={
        <Link href="/sign-in" className="font-semibold text-accent underline-offset-4 hover:underline">
          Back to sign in
        </Link>
      }
    >
      <ForgotPasswordForm />
    </AuthFrame>
  );
}
