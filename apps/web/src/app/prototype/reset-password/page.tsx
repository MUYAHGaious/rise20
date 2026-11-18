import type { Metadata } from "next";
import Link from "next/link";
import { AuthFrame } from "@/components/auth/AuthFrame";
import { ResetPasswordForm } from "@/components/auth/AuthForms";

export const metadata: Metadata = { title: "Choose a new password" };

export default function ResetPasswordPage() {
  return (
    <AuthFrame
      title="Choose a new password"
      intro="You’ll be signed out on every device when you change it."
      panelTitle="A fresh start for your account."
      panelText="Pick a password you don’t use anywhere else."
      footer={
        <Link href="/prototype/sign-in" className="font-semibold text-accent underline-offset-4 hover:underline">
          Back to sign in
        </Link>
      }
    >
      <ResetPasswordForm />
    </AuthFrame>
  );
}
