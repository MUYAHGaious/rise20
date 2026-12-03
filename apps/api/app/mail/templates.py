"""Email bodies, as plain text and HTML. Short, with one clear action and its expiry.

Emails to an address that is not confirmed yet carry no member-typed text,
so a stranger cannot use the sign-up form to send their own words to someone.
"""

from app.mail.layout import Content, render
from app.mail.sender import Email


def verify_email(to: str, link: str, hours: int) -> Email:
    return Email(
        to=to,
        subject="Confirm your email for RISE 20",
        text=(
            "Hello,\n\n"
            "Confirm your email address to finish creating your RISE 20 account:\n\n"
            f"{link}\n\n"
            f"This link expires in {hours} hours. If you didn't create an account, ignore this email.\n"
        ),
        html=render(
            Content(
                heading="Confirm your email",
                paragraphs=("Confirm your email address to finish creating your RISE 20 account.",),
                note=f"This link expires in {hours} hours. If you didn't create an account, ignore this email.",
                action=("Confirm my email", link),
            )
        ),
    )


def already_registered(to: str, link: str) -> Email:
    return Email(
        to=to,
        subject="You already have a RISE 20 account",
        text=(
            "Someone tried to create a RISE 20 account with this email address, "
            "but it already has one.\n\n"
            f"If it was you, sign in or reset your password here:\n\n{link}\n\n"
            "If it wasn't you, you can ignore this email. Your account has not changed.\n"
        ),
        html=render(
            Content(
                heading="You already have an account",
                paragraphs=(
                    "Someone tried to create a RISE 20 account with this email address, but it already has one.",
                ),
                note="If it wasn't you, you can ignore this email. Your account has not changed.",
                action=("Sign in or reset password", link),
            )
        ),
    )


def otp_login(to: str, code: str, minutes: int) -> Email:
    return Email(
        to=to,
        subject="Your RISE 20 login code",
        text=(
            "Hello,\n\n"
            f"Your RISE 20 login code is: {code}\n\n"
            f"Enter this code on the sign-in page to log in. "
            f"It expires in {minutes} minutes.\n\n"
            "If you didn't request this code, you can ignore this email.\n"
        ),
        html=render(
            Content(
                heading="Your login code",
                paragraphs=("Enter this code on the sign-in page to log in.",),
                note=f"It expires in {minutes} minutes. If you didn't request it, you can ignore this email.",
                code=code,
            )
        ),
    )


def reset_password(to: str, name: str, link: str, minutes: int) -> Email:
    return Email(
        to=to,
        subject="Reset your RISE 20 password",
        text=(
            f"Hello {name},\n\n"
            "Use this link to choose a new password:\n\n"
            f"{link}\n\n"
            f"It works once and expires in {minutes} minutes. "
            "If you didn't ask for this, ignore this email. Your password has not changed.\n"
        ),
        html=render(
            Content(
                heading="Reset your password",
                paragraphs=(
                    f"Hello {name},",
                    "Use the button below to choose a new password.",
                ),
                note=f"The link works once and expires in {minutes} minutes. If you didn't ask for this, ignore this email. Your password has not changed.",
                action=("Choose a new password", link),
            )
        ),
    )


def password_changed(to: str, name: str) -> Email:
    return Email(
        to=to,
        subject="Your RISE 20 password was changed",
        text=(
            f"Hello {name},\n\n"
            "Your password was just changed and you were signed out on your other devices.\n\n"
            "If this wasn't you, reset your password straight away and contact support.\n"
        ),
        html=render(
            Content(
                heading="Your password was changed",
                paragraphs=(
                    f"Hello {name},",
                    "Your password was just changed and you were signed out on your other devices.",
                ),
                note="If this wasn't you, reset your password straight away and contact support.",
            )
        ),
    )


def notification(to: str, name: str, title: str, body: str, link: str) -> Email:
    return Email(
        to=to,
        subject=f"RISE 20: {title}",
        text=(
            f"Hello {name},\n\n{body}\n\nOpen RISE 20: {link}\n\n"
            "You can choose which emails you receive in Profile, under notifications.\n"
        ),
        html=render(
            Content(
                heading=title,
                paragraphs=(
                    f"Hello {name},",
                    body,
                ),
                note="You can choose which emails you receive in Profile, under notifications.",
                action=("Open RISE 20", link),
            )
        ),
    )
