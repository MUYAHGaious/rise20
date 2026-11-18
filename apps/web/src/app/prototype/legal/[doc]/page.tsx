import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Logo } from "@/components/brand/Logo";
import { PrototypeBanner } from "@/components/ui/PrototypeBanner";

/**
 * Terms, privacy notice and community rules. The text here is a draft outline
 * only: the PRD (§19, §24) requires the client's own wording and legal review
 * before launch.
 */
const DOCS = {
  terms: {
    title: "Terms of use",
    sections: [
      ["Who can use RISE 20", "Membership rules and account responsibilities."],
      ["What RISE 20 is", "A community platform. It does not collect, hold or move money, and it makes no financial promises."],
      ["Your account", "Keeping your sign-in details safe; when accounts can be suspended or closed."],
      ["Changes and contact", "How members are told about changes, and how to reach the team."],
    ],
  },
  privacy: {
    title: "Privacy notice",
    sections: [
      ["What we collect", "Display name, username, email, country, and an optional phone or WhatsApp number."],
      ["Who can see it", "Your phone, WhatsApp and email stay hidden unless you choose to share them, and you can stop sharing at any time."],
      ["How long we keep it", "Retention periods for chat messages, invitation records and closed accounts."],
      ["Your choices", "How to see, correct or close your account, and who to contact."],
    ],
  },
  rules: {
    title: "Community rules",
    sections: [
      ["Be respectful", "No harassment, threats or hateful content."],
      ["Keep it private", "Do not share another member’s contact details without their permission."],
      ["No spam", "Do not flood chats or misuse invitation links."],
      ["Reporting", "Use the report button on a message or member. Moderators review every report."],
    ],
  },
} as const;

type Doc = keyof typeof DOCS;

export function generateStaticParams() {
  return Object.keys(DOCS).map((doc) => ({ doc }));
}

export async function generateMetadata(props: PageProps<"/prototype/legal/[doc]">): Promise<Metadata> {
  const { doc } = await props.params;
  return { title: doc in DOCS ? DOCS[doc as Doc].title : "Not found" };
}

export default async function LegalPage(props: PageProps<"/prototype/legal/[doc]">) {
  const { doc } = await props.params;
  if (!(doc in DOCS)) notFound();
  const { title, sections } = DOCS[doc as Doc];
  return (
    <>
      <PrototypeBanner />
      <main className="mx-auto w-full max-w-2xl px-5 py-6">
        <Link href="/prototype" className="inline-block">
          <Logo size={38} />
        </Link>
        <article className="mt-6 rounded-[1.75rem] bg-surface p-6 shadow-[0_10px_30px_-20px_rgb(16_27_48/0.35)] ring-1 ring-navy/5 sm:p-8">
          <p className="mb-4 w-fit rounded-full bg-gold px-3 py-1 text-sm font-semibold text-on-gold">Draft, pending legal review</p>
          <h1 className="font-display text-3xl font-bold tracking-tight">{title}</h1>
          <p className="mt-2 text-muted">This outline shows what the final text will cover. The wording comes from the RISE 20 team after legal review.</p>
          <div className="mt-6 grid gap-5">
            {sections.map(([heading, text]) => (
              <section key={heading}>
                <h2 className="font-display text-lg font-semibold tracking-tight">{heading}</h2>
                <p className="mt-1 text-muted">{text}</p>
              </section>
            ))}
          </div>
        </article>
        <nav aria-label="Legal" className="mt-6 flex flex-wrap gap-x-6 gap-y-2 text-sm">
          {(Object.keys(DOCS) as Doc[]).map((d) => (
            <Link key={d} href={`/prototype/legal/${d}`} aria-current={d === doc ? "page" : undefined} className="min-h-11 py-2 font-medium text-accent underline-offset-4 hover:underline aria-[current=page]:text-fg">
              {DOCS[d].title}
            </Link>
          ))}
        </nav>
      </main>
    </>
  );
}
