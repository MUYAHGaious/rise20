"use client";

import { useState } from "react";
import { buttonPrimary, hintClass, inputClass, labelClass } from "@/components/ui/layout";

/** Mirrors RegisterRequest in the API contract. */
export function RegisterForm() {
  const [sent, setSent] = useState(false);
  const [password, setPassword] = useState("");
  const tooShort = password.length > 0 && password.length < 12;

  if (sent) {
    return (
      <div role="status" className="rounded-xl bg-ink/60 p-4">
        <h2 className="font-semibold">Check your email</h2>
        <p className="mt-1 text-muted">
          If this address can be used, we’ve sent a link to confirm it. The link expires in 24 hours.
        </p>
      </div>
    );
  }

  return (
    <form
      noValidate={false}
      onSubmit={(e) => {
        e.preventDefault();
        if (!tooShort) setSent(true);
      }}
      className="grid gap-4"
    >
      <div>
        <label htmlFor="display_name" className={labelClass}>Display name</label>
        <input id="display_name" name="display_name" required maxLength={60} autoComplete="name" className={inputClass} />
      </div>
      <div>
        <label htmlFor="username" className={labelClass}>Username</label>
        <input id="username" name="username" required pattern="[A-Za-z0-9_]{3,30}" autoComplete="username" aria-describedby="username-hint" className={inputClass} />
        <p id="username-hint" className={hintClass}>3–30 letters, numbers or underscores.</p>
      </div>
      <div>
        <label htmlFor="email" className={labelClass}>Email</label>
        <input id="email" name="email" type="email" required autoComplete="email" className={inputClass} />
      </div>
      <div>
        <label htmlFor="country" className={labelClass}>Country</label>
        <select id="country" name="country" required defaultValue="CM" className={inputClass}>
          <option value="CM">Cameroon</option>
          <option value="GA">Gabon</option>
          <option value="TD">Chad</option>
          <option value="CF">Central African Republic</option>
          <option value="CG">Congo</option>
          <option value="GQ">Equatorial Guinea</option>
          <option value="NG">Nigeria</option>
          <option value="FR">France</option>
        </select>
      </div>
      <div>
        <label htmlFor="phone" className={labelClass}>Phone (optional)</label>
        <input id="phone" name="phone" type="tel" inputMode="tel" autoComplete="tel" placeholder="+237 6XX XX XX XX" aria-describedby="phone-hint" className={inputClass} />
        <p id="phone-hint" className={hintClass}>Hidden from other members unless you choose to share it.</p>
      </div>
      <div>
        <label htmlFor="password" className={labelClass}>Password</label>
        <input
          id="password"
          name="password"
          type="password"
          required
          minLength={12}
          autoComplete="new-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          aria-invalid={tooShort}
          aria-describedby="password-hint"
          className={inputClass}
        />
        <p id="password-hint" className={`${hintClass} ${tooShort ? "text-declined-text" : ""}`}>
          At least 12 characters. A short phrase is easy to remember.
        </p>
      </div>
      <button type="submit" className={buttonPrimary}>Create account</button>
    </form>
  );
}
