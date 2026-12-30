import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { getTranslations } from "next-intl/server";
import { AuthFrame } from "@/components/auth/AuthFrame";
import { RegisterForm } from "@/components/auth/AuthForms";
import { getOptionalMember, serverApi } from "@/lib/api/server";

export const metadata: Metadata = { title: "Create an account" };

/** Sign-up is by invitation: the form appears only for a valid, unused, unexpired link. */
export default async function RegisterPage(props: PageProps<"/register">) {
  if (await getOptionalMember()) redirect("/home");
  const t = await getTranslations("auth");
  const params = await props.searchParams;
  const token = typeof params.token === "string" ? params.token : null;
  let valid = false;
  let expiresAt: string | null = null;
  if (token) {
    const api = await serverApi();
    const { data } = await api.GET("/api/v1/invitations/check/{token}", { params: { path: { token } } });
    valid = data?.valid ?? false;
    expiresAt = data?.expires_at ?? null;
  }
  return (
    <AuthFrame
      title={t("registerTitle")}
      intro={valid ? t("registerIntro") : "RISE 20 is private. You can join with an invitation link from a member."}
      panelTitle={t("registerPanelTitle")}
      panelText={t("registerPanelText")}
      footer={
        <>
          {t("alreadyMember")}{" "}
          <Link href="/sign-in" className="font-semibold text-accent underline-offset-4 hover:underline">
            {t("signInButton")}
          </Link>
        </>
      }
    >
      {valid && token ? (
        <>
          {expiresAt ? (
            <p className="mb-6 border-l-2 border-gold pl-4 text-sm">
              Your invitation is valid until{" "}
              <strong>
                {new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", day: "numeric", month: "short", timeZone: "Africa/Douala" }).format(new Date(expiresAt))}
              </strong>
              .
            </p>
          ) : null}
          <RegisterForm token={token} />
        </>
      ) : (
        <div role="status" className="border-l-2 border-gold py-1 pl-4">
          <h2 className="font-display text-lg font-semibold">{token ? "This invitation can’t be used" : "You need an invitation"}</h2>
          <p className="mt-1 text-muted">
            {token
              ? "It has expired, was already used, or was revoked. Ask the member who invited you for a new link; each link works once and lasts 6 hours."
              : "Ask a member to create an invitation link for you, then open it on this device."}
          </p>
        </div>
      )}
    </AuthFrame>
  );
}
