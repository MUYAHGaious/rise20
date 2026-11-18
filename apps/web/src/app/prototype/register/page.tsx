import type { Metadata } from "next";
import Link from "next/link";
import { AuthFrame } from "@/components/auth/AuthFrame";
import { RegisterForm } from "@/components/auth/RegisterForm";

export const metadata: Metadata = { title: "Create an account" };

export default function RegisterPage() {
  return (
    <AuthFrame
      title="Create an account"
      intro="We only ask for what we need."
      panelTitle="Take your place on the board."
      panelText="Create your account, confirm your email, and meet the members around you."
      footer={
        <>
          Already a member?{" "}
          <Link href="/prototype/sign-in" className="font-semibold text-accent underline-offset-4 hover:underline">
            Sign in
          </Link>
        </>
      }
    >
      <RegisterForm />
    </AuthFrame>
  );
}
