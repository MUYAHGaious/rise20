"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useId, useState, type ReactNode } from "react";
import { buttonPrimary, hintClass, inputClass, labelClass } from "@/components/ui/layout";

type Errors = Record<string, string>;

/** A labelled input that shows its error underneath and links it for screen readers. */
function Field({
  name,
  label,
  error,
  hint,
  aside,
  ...input
}: {
  name: string;
  label: string;
  error?: string;
  hint?: string;
  aside?: ReactNode;
} & React.InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  const describedBy = [error ? `${id}-error` : null, hint ? `${id}-hint` : null].filter(Boolean).join(" ") || undefined;
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3">
        <label htmlFor={id} className={labelClass}>
          {label}
        </label>
        {aside}
      </div>
      <input id={id} name={name} aria-invalid={error ? true : undefined} aria-describedby={describedBy} className={inputClass} {...input} />
      {error ? (
        <p id={`${id}-error`} className="mt-1.5 text-sm font-medium text-declined-text">
          {error}
        </p>
      ) : hint ? (
        <p id={`${id}-hint`} className={hintClass}>
          {hint}
        </p>
      ) : null}
    </div>
  );
}

function ErrorSummary({ errors }: { errors: Errors }) {
  const count = Object.keys(errors).length;
  if (count === 0) return null;
  return (
    <p role="alert" className="rounded-2xl bg-declined/10 px-4 py-3 text-sm font-medium text-declined-text ring-1 ring-declined">
      {count === 1 ? "Fix the field marked below, then try again." : `Fix the ${count} fields marked below, then try again.`}
    </p>
  );
}

function Done({ title, text, children }: { title: string; text: string; children?: ReactNode }) {
  return (
    <div role="status" className="rounded-2xl bg-ink p-5">
      <h2 className="font-display text-lg font-semibold">{title}</h2>
      <p className="mt-1 text-muted">{text}</p>
      {children}
    </div>
  );
}

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export function SignInForm() {
  const router = useRouter();
  const [errors, setErrors] = useState<Errors>({});
  return (
    <form
      noValidate
      onSubmit={(e) => {
        e.preventDefault();
        const data = new FormData(e.currentTarget);
        const next: Errors = {};
        if (!String(data.get("identifier") ?? "").trim()) next.identifier = "Enter your email or username.";
        if (!String(data.get("password") ?? "")) next.password = "Enter your password.";
        setErrors(next);
        if (Object.keys(next).length === 0) router.push("/prototype/home");
      }}
      className="grid gap-4"
    >
      <ErrorSummary errors={errors} />
      <Field name="identifier" label="Email or username" autoComplete="username" error={errors.identifier} />
      <Field
        name="password"
        label="Password"
        type="password"
        autoComplete="current-password"
        error={errors.password}
        aside={
          <Link href="/prototype/forgot-password" className="text-sm font-medium text-accent underline-offset-4 hover:underline">
            Forgot password?
          </Link>
        }
      />
      <button type="submit" className={buttonPrimary}>
        Sign in
      </button>
    </form>
  );
}

export function ForgotPasswordForm() {
  const [errors, setErrors] = useState<Errors>({});
  const [sent, setSent] = useState(false);
  if (sent) {
    return <Done title="Check your email" text="If an account uses that address, we’ve sent a link to choose a new password. The link expires in 30 minutes." />;
  }
  return (
    <form
      noValidate
      onSubmit={(e) => {
        e.preventDefault();
        const email = String(new FormData(e.currentTarget).get("email") ?? "").trim();
        const next: Errors = EMAIL.test(email) ? {} : { email: "Enter an email address, like name@example.com." };
        setErrors(next);
        if (!next.email) setSent(true);
      }}
      className="grid gap-4"
    >
      <ErrorSummary errors={errors} />
      <Field name="email" label="Email" type="email" autoComplete="email" error={errors.email} />
      <button type="submit" className={buttonPrimary}>
        Send reset link
      </button>
    </form>
  );
}

export function ResetPasswordForm() {
  const [errors, setErrors] = useState<Errors>({});
  const [done, setDone] = useState(false);
  if (done) {
    return (
      <Done title="Password changed" text="You’ve been signed out everywhere. Sign in with your new password.">
        <Link href="/prototype/sign-in" className={`${buttonPrimary} mt-4`}>
          Sign in
        </Link>
      </Done>
    );
  }
  return (
    <form
      noValidate
      onSubmit={(e) => {
        e.preventDefault();
        const data = new FormData(e.currentTarget);
        const password = String(data.get("password") ?? "");
        const again = String(data.get("again") ?? "");
        const next: Errors = {};
        if (password.length < 12) next.password = "Use at least 12 characters.";
        if (again !== password) next.again = "The two passwords don’t match.";
        setErrors(next);
        if (Object.keys(next).length === 0) setDone(true);
      }}
      className="grid gap-4"
    >
      <ErrorSummary errors={errors} />
      <Field name="password" label="New password" type="password" autoComplete="new-password" error={errors.password} hint="At least 12 characters. A short phrase is easy to remember." />
      <Field name="again" label="Repeat new password" type="password" autoComplete="new-password" error={errors.again} />
      <button type="submit" className={buttonPrimary}>
        Change password
      </button>
    </form>
  );
}

const COUNTRIES = [
  ["CM", "Cameroon"],
  ["GA", "Gabon"],
  ["TD", "Chad"],
  ["CF", "Central African Republic"],
  ["CG", "Congo"],
  ["GQ", "Equatorial Guinea"],
  ["NG", "Nigeria"],
  ["FR", "France"],
] as const;

/** Mirrors RegisterRequest in the API contract. */
export function RegisterForm() {
  const [errors, setErrors] = useState<Errors>({});
  const [sent, setSent] = useState(false);
  const countryId = useId();
  if (sent) {
    return <Done title="Check your email" text="If this address can be used, we’ve sent a link to confirm it. The link expires in 24 hours." />;
  }
  return (
    <form
      noValidate
      onSubmit={(e) => {
        e.preventDefault();
        const data = new FormData(e.currentTarget);
        const get = (k: string) => String(data.get(k) ?? "").trim();
        const next: Errors = {};
        if (!get("display_name")) next.display_name = "Enter the name other members will see.";
        if (!/^[A-Za-z0-9_]{3,30}$/.test(get("username"))) next.username = "Use 3–30 letters, numbers or underscores.";
        if (!EMAIL.test(get("email"))) next.email = "Enter an email address, like name@example.com.";
        if (get("phone") && !/^\+?[0-9 ()-]{6,20}$/.test(get("phone"))) next.phone = "Enter a phone number with digits only, like +237 6XX XX XX XX.";
        if (String(data.get("password") ?? "").length < 12) next.password = "Use at least 12 characters.";
        setErrors(next);
        if (Object.keys(next).length === 0) setSent(true);
      }}
      className="grid gap-4"
    >
      <ErrorSummary errors={errors} />
      <Field name="display_name" label="Display name" maxLength={60} autoComplete="name" error={errors.display_name} />
      <Field name="username" label="Username" autoComplete="username" error={errors.username} hint="3–30 letters, numbers or underscores." />
      <Field name="email" label="Email" type="email" autoComplete="email" error={errors.email} />
      <div>
        <label htmlFor={countryId} className={labelClass}>
          Country
        </label>
        <select id={countryId} name="country" defaultValue="CM" className={inputClass}>
          {COUNTRIES.map(([code, name]) => (
            <option key={code} value={code}>
              {name}
            </option>
          ))}
        </select>
      </div>
      <Field name="phone" label="Phone (optional)" type="tel" inputMode="tel" autoComplete="tel" placeholder="+237 6XX XX XX XX" error={errors.phone} hint="Hidden from other members unless you choose to share it." />
      <Field name="password" label="Password" type="password" autoComplete="new-password" error={errors.password} hint="At least 12 characters. A short phrase is easy to remember." />
      <button type="submit" className={buttonPrimary}>
        Create account
      </button>
    </form>
  );
}
