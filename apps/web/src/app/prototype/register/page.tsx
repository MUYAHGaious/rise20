import type { Metadata } from "next";
import Link from "next/link";
import { getTranslations } from "next-intl/server";
import { AuthFrame } from "@/components/auth/AuthFrame";
import { RegisterForm } from "@/components/auth/AuthForms";

export const metadata: Metadata = { title: "Create an account" };

export default async function RegisterPage() {
  const t = await getTranslations("auth");
  return (
    <AuthFrame
      title={t("registerTitle")}
      intro={t("registerIntro")}
      panelTitle={t("registerPanelTitle")}
      panelText={t("registerPanelText")}
      footer={
        <>
          {t("alreadyMember")}{" "}
          <Link href="/prototype/sign-in" className="font-semibold text-accent underline-offset-4 hover:underline">
            {t("signInButton")}
          </Link>
        </>
      }
    >
      <RegisterForm />
    </AuthFrame>
  );
}
