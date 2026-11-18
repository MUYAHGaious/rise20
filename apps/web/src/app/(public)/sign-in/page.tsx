import type { Metadata } from "next";
import Link from "next/link";
import { getTranslations } from "next-intl/server";
import { AuthFrame } from "@/components/auth/AuthFrame";
import { SignInForm } from "@/components/auth/AuthForms";

export const metadata: Metadata = { title: "Sign in" };

export default async function SignInPage(props: PageProps<"/sign-in">) {
  const params = await props.searchParams;
  const notice = typeof params.notice === "string" ? params.notice : undefined;
  const t = await getTranslations("auth");
  return (
    <AuthFrame
      title={t("signInTitle")}
      intro={t("signInIntro")}
      panelTitle={t("signInPanelTitle")}
      panelText={t("signInPanelText")}
      footer={
        <>
          {t("newHere")}{" "}
          <Link href="/register" className="font-semibold text-accent underline-offset-4 hover:underline">
            {t("createAccount")}
          </Link>
        </>
      }
    >
      <SignInForm notice={notice} />
    </AuthFrame>
  );
}
