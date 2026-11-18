import { redirect } from "next/navigation";

/** Invitation links point here (/join?token=…); the sign-up page checks the link. */
export default async function JoinPage(props: PageProps<"/join">) {
  const params = await props.searchParams;
  const token = typeof params.token === "string" ? params.token : "";
  redirect(token ? `/register?token=${encodeURIComponent(token)}` : "/register");
}
