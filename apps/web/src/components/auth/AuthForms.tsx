"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { buttonPrimary, hintClass, inputClass, labelClass } from "@/components/ui/layout";
import { api, errorCode, errorMessage, fieldErrors } from "@/lib/api/client";

type Errors = Record<string, string>;

/** A labelled input that shows its error underneath and links it for screen readers. */
function Field({
  name,
  label,
  error,
  hint,
  aside,
  toggleable,
  ...input
}: {
  name: string;
  label: string;
  error?: string;
  hint?: string;
  aside?: ReactNode;
  toggleable?: boolean;
} & React.InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  const describedBy = [error ? `${id}-error` : null, hint ? `${id}-hint` : null].filter(Boolean).join(" ") || undefined;
  const [show, setShow] = useState(false);
  const isPassword = input.type === "password";
  const resolvedType = isPassword && toggleable ? (show ? "text" : "password") : input.type;
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3">
        <label htmlFor={id} className={labelClass}>
          {label}
        </label>
        {aside}
      </div>
      <div className="relative">
        {/* type goes after the spread: input.type still holds "password" and would overwrite it. */}
        <input id={id} name={name} aria-invalid={error ? true : undefined} aria-describedby={describedBy} className={inputClass} {...input} type={resolvedType} />
        {isPassword && toggleable && (
          <button
            type="button"
            onClick={() => setShow((s) => !s)}
            aria-label={show ? "Hide password" : "Show password"}
            className="absolute inset-y-0 right-0 flex items-center pr-3 text-muted hover:text-foreground"
          >
            {show ? (
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" className="h-5 w-5">
                <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94" />
                <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.7 18.7 0 0 1-2.16 3.19" />
                <line x1={1} y1={1} x2={23} y2={23} />
              </svg>
            ) : (
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" className="h-5 w-5">
                <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                <circle cx={12} cy={12} r={3} />
              </svg>
            )}
          </button>
        )}
      </div>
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

function ErrorSummary({ errors, message }: { errors: Errors; message?: string | null }) {
  const count = Object.keys(errors).length;
  const text = message ?? (count === 0 ? null : count === 1 ? "Fix the field marked below, then try again." : `Fix the ${count} fields marked below, then try again.`);
  if (!text) return null;
  return (
    <p role="alert" className="rounded-2xl bg-declined/10 px-4 py-3 text-sm font-medium text-declined-text ring-1 ring-declined">
      {text}
    </p>
  );
}

function Done({ title, text, children }: { title: string; text: string; children?: ReactNode }) {
  return (
    <div role="status" className="border-l-2 border-gold py-1 pl-4">
      <h2 className="font-display text-lg font-semibold">{title}</h2>
      <p className="mt-1 text-muted">{text}</p>
      {children}
    </div>
  );
}

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export function SignInForm({ notice }: { notice?: string }) {
  const router = useRouter();
  const [errors, setErrors] = useState<Errors>({});
  const [message, setMessage] = useState<string | null>(
    notice === "verify" ? "Confirm your email address first. Check your inbox for the link." : null,
  );
  const [unverifiedEmail, setUnverifiedEmail] = useState<string | null>(null);
  const [resent, setResent] = useState(false);
  const [busy, setBusy] = useState(false);
  return (
    <form
      noValidate
      onSubmit={async (e) => {
        e.preventDefault();
        const data = new FormData(e.currentTarget);
        const identifier = String(data.get("identifier") ?? "").trim();
        const password = String(data.get("password") ?? "");
        const next: Errors = {};
        if (!identifier) next.identifier = "Enter your email or username.";
        if (!password) next.password = "Enter your password.";
        setErrors(next);
        setMessage(null);
        if (Object.keys(next).length > 0) return;
        setBusy(true);
        const { error } = await api.POST("/api/v1/auth/login", { body: { identifier, password } });
        setBusy(false);
        if (error) {
          setMessage(errorMessage(error));
          setUnverifiedEmail(errorCode(error) === "email_not_verified" && identifier.includes("@") ? identifier : null);
          return;
        }
        router.push("/home");
        router.refresh();
      }}
      className="grid gap-4"
    >
      <ErrorSummary errors={errors} message={message} />
      {unverifiedEmail ? (
        <button
          type="button"
          disabled={resent}
          onClick={async () => {
            await api.POST("/api/v1/auth/resend-verification", { body: { email: unverifiedEmail } });
            setResent(true);
          }}
          className="justify-self-start text-sm font-semibold text-accent underline-offset-4 hover:underline disabled:opacity-60"
        >
          {resent ? "We’ve sent a new link. Check your email." : "Send the confirmation link again"}
        </button>
      ) : null}
      <Field name="identifier" label="Email or username" autoComplete="username" error={errors.identifier} />
      <Field
        name="password"
        label="Password"
        type="password"
        autoComplete="current-password"
        error={errors.password}
        toggleable
        aside={
          <Link href="/forgot-password" className="text-sm font-medium text-accent underline-offset-4 hover:underline">
            Forgot password?
          </Link>
        }
      />
      <button type="submit" disabled={busy} className={buttonPrimary}>
        {busy ? "Signing in…" : "Sign in"}
      </button>
    </form>
  );
}

export function ForgotPasswordForm() {
  const [errors, setErrors] = useState<Errors>({});
  const [message, setMessage] = useState<string | null>(null);
  const [sent, setSent] = useState(false);
  if (sent) {
    return <Done title="Check your email" text="If an account uses that address, we’ve sent a link to choose a new password. The link expires in 30 minutes." />;
  }
  return (
    <form
      noValidate
      onSubmit={async (e) => {
        e.preventDefault();
        const email = String(new FormData(e.currentTarget).get("email") ?? "").trim();
        const next: Errors = EMAIL.test(email) ? {} : { email: "Enter an email address, like name@example.com." };
        setErrors(next);
        if (next.email) return;
        const { error } = await api.POST("/api/v1/auth/forgot-password", { body: { email } });
        if (error) setMessage(errorMessage(error));
        else setSent(true);
      }}
      className="grid gap-4"
    >
      <ErrorSummary errors={errors} message={message} />
      <Field name="email" label="Email" type="email" autoComplete="email" error={errors.email} />
      <button type="submit" className={buttonPrimary}>
        Send reset link
      </button>
    </form>
  );
}

export function ResetPasswordForm({ token }: { token: string | null }) {
  const [errors, setErrors] = useState<Errors>({});
  const [message, setMessage] = useState<string | null>(
    token ? null : "This link is incomplete. Open the link from your email again, or request a new one.",
  );
  const [done, setDone] = useState(false);
  if (done) {
    return (
      <Done title="Password changed" text="You’ve been signed out everywhere. Sign in with your new password.">
        <Link href="/sign-in" className={`${buttonPrimary} mt-4`}>
          Sign in
        </Link>
      </Done>
    );
  }
  return (
    <form
      noValidate
      onSubmit={async (e) => {
        e.preventDefault();
        const data = new FormData(e.currentTarget);
        const password = String(data.get("password") ?? "");
        const again = String(data.get("again") ?? "");
        const next: Errors = {};
        if (password.length < 12) next.password = "Use at least 12 characters.";
        if (again !== password) next.again = "The two passwords don’t match.";
        setErrors(next);
        setMessage(null);
        if (Object.keys(next).length > 0 || !token) return;
        const { error } = await api.POST("/api/v1/auth/reset-password", { body: { token, new_password: password } });
        if (error) {
          const fields = fieldErrors(error);
          if (fields.new_password) setErrors({ password: fields.new_password });
          else setMessage(errorMessage(error));
          return;
        }
        setDone(true);
      }}
      className="grid gap-4"
    >
      <ErrorSummary errors={errors} message={message} />
      <Field name="password" label="New password" type="password" autoComplete="new-password" error={errors.password} toggleable hint="At least 12 characters. A short phrase is easy to remember." />
      <Field name="again" label="Repeat new password" type="password" autoComplete="new-password" error={errors.again} />
      <button type="submit" className={buttonPrimary}>
        Change password
      </button>
    </form>
  );
}

/** Confirms the address from the email link. Opening the link twice is harmless. */
export function VerifyEmail({ token }: { token: string | null }) {
  const [state, setState] = useState<"working" | "done" | "failed">(token ? "working" : "failed");
  const [message, setMessage] = useState("This link is incomplete. Open the link from your email again.");
  const sent = useRef(false);
  useEffect(() => {
    if (!token || sent.current) return;
    sent.current = true;
    void api.POST("/api/v1/auth/verify-email", { body: { token } }).then(({ error }) => {
      if (error) {
        setMessage(errorMessage(error));
        setState("failed");
      } else {
        setState("done");
      }
    });
  }, [token]);
  if (state === "working") return <p role="status" className="text-muted">Confirming your email…</p>;
  if (state === "failed") {
    return (
      <Done title="We couldn’t confirm your email" text={message}>
        <Link href="/sign-in" className={`${buttonPrimary} mt-4`}>
          Go to sign in
        </Link>
      </Done>
    );
  }
  return (
    <Done title="Email confirmed" text="Your account is ready. Sign in to see your dashboard.">
      <Link href="/sign-in" className={`${buttonPrimary} mt-4`}>
        Sign in
      </Link>
    </Done>
  );
}

/** Every country in the world (ISO 2 + English name), alphabetical. The API
accepts any ISO 2 code, so sign-up is open worldwide. */
const COUNTRIES: [string, string][] = (() => {
  const names = new Intl.DisplayNames(["en"], { type: "region" });
  const regionCodes = (
    Intl as unknown as { supportedValuesOf: (key: "region") => string[] }
  ).supportedValuesOf("region");
  const list = regionCodes.map(
    (code) => [code, names.of(code) ?? code] as [string, string],
  );
  return list.sort((a, b) => a[1].localeCompare(b[1]));
})();

/** Mirrors RegisterRequest in the API contract. Needs a valid invitation link (PRD §12; invitation-only). */
export function RegisterForm({ token }: { token: string }) {
  const [errors, setErrors] = useState<Errors>({});
  const [message, setMessage] = useState<string | null>(null);
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const countryId = useId();
  if (sent) {
    return <Done title="Check your email" text="If this address can be used, we’ve sent a link to confirm it. The link expires in 24 hours." />;
  }
  return (
    <form
      noValidate
      onSubmit={async (e) => {
        e.preventDefault();
        const data = new FormData(e.currentTarget);
        const get = (k: string) => String(data.get(k) ?? "").trim();
        const next: Errors = {};
        if (!get("display_name")) next.display_name = "Enter the name other members will see.";
        if (!/^[A-Za-z0-9_]{3,30}$/.test(get("username"))) next.username = "Use 3–30 letters, numbers or underscores.";
        if (!EMAIL.test(get("email"))) next.email = "Enter an email address, like name@example.com.";
        if (!/^\+?[0-9 ()-]{6,20}$/.test(get("phone"))) next.phone = "Enter your phone number, like +237 6XX XX XX XX.";
        if (String(data.get("password") ?? "").length < 12) next.password = "Use at least 12 characters.";
        if (String(data.get("confirm_password") ?? "") !== String(data.get("password") ?? ""))
          next.confirm_password = "The two passwords do not match.";
        setErrors(next);
        setMessage(null);
        if (Object.keys(next).length > 0) return;
        setBusy(true);
        const { error } = await api.POST("/api/v1/auth/register", {
          body: {
            display_name: get("display_name"),
            username: get("username"),
            email: get("email"),
            phone: get("phone"),
            country: get("country"),
            password: String(data.get("password") ?? ""),
            invitation_token: token,
          },
        });
        setBusy(false);
        if (error) {
          const fields = fieldErrors(error);
          if (Object.keys(fields).length > 0) setErrors(fields);
          else setMessage(errorMessage(error));
          return;
        }
        setSent(true);
      }}
      className="grid gap-4"
    >
      <ErrorSummary errors={errors} message={message} />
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
      <Field
        name="phone"
        label="Phone number"
        type="tel"
        inputMode="tel"
        autoComplete="tel"
        placeholder="+237 6XX XX XX XX"
        error={errors.phone}
        hint="One account per phone number. Hidden from other members unless you share it."
      />
      <Field name="password" label="Password" type="password" autoComplete="new-password" error={errors.password} toggleable hint="At least 12 characters. A short phrase is easy to remember." />
      <Field name="confirm_password" label="Confirm password" type="password" autoComplete="new-password" error={errors.confirm_password} toggleable hint="Type the same password again." />
      <p className="text-sm text-muted">Only one account can be created per device and per phone number.</p>
      <button type="submit" disabled={busy} className={buttonPrimary}>
        {busy ? "Creating your account…" : "Create account"}
      </button>
    </form>
  );
}
