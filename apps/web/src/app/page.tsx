import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { LandingExperience } from "@/components/landing/LandingExperience";

export const metadata: Metadata = { title: "Welcome" };

export default async function WelcomePage() {
  const t = await getTranslations("welcome");
  const tc = await getTranslations("common");
  return (
    <LandingExperience
      copy={{
        signIn: t("signIn"),
        create: t("create"),
        support: t("support"),
        terms: t("terms"),
        privacy: t("privacy"),
        rules: t("rules"),
        themeToDark: tc("themeToDark"),
        themeToLight: tc("themeToLight"),
      }}
    />
  );
}
