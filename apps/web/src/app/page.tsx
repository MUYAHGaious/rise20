import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { LandingExperience } from "@/components/landing/LandingExperience";
import { getOptionalMember, isStaff } from "@/lib/api/server";

export const metadata: Metadata = { title: "Welcome" };

export default async function WelcomePage() {
  const [t, tc, me] = await Promise.all([
    getTranslations("welcome"),
    getTranslations("common"),
    getOptionalMember(),
  ]);
  return (
    <LandingExperience
      member={
        me
          ? {
              name: me.display_name,
              initials: me.initials,
              avatarUrl: me.avatar_url,
              staff: isStaff(me.role),
            }
          : null
      }
      copy={{
        signIn: t("signIn"),
        dashboard: t("dashboard"),
        myBoard: t("myBoard"),
        admin: t("admin"),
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
