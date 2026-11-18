import { useTranslations } from "next-intl";

export function PrototypeBanner() {
  const t = useTranslations("common");
  return <p className="bg-gold px-4 py-1.5 text-center text-xs font-semibold text-on-gold">{t("prototype")}</p>;
}
