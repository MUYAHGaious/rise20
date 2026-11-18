import type { Metadata } from "next";
import Link from "next/link";
import { AuthFrame } from "@/components/auth/AuthFrame";
import { VerifyEmail } from "@/components/auth/AuthForms";

export const metadata: Metadata = { title: "Confirm your email" };

export default async function VerifyEmailPage(props: PageProps<"/verify-email">) {
  const params = await props.searchParams;
  const token = typeof params.token === "string" ? params.token : null;
  return (
    <AuthFrame
      title="Confirm your email"
      intro="One moment while we check your link."
      panelTitle="Almost there."
      panelText="Once your email is confirmed you can sign in."
      footer={
        <Link href="/sign-in" className="font-semibold text-accent underline-offset-4 hover:underline">
          Back to sign in
        </Link>
      }
    >
      <VerifyEmail token={token} />
    </AuthFrame>
  );
}
