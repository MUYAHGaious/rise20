"""Phone numbers: accepted in local or international form, stored in E.164."""

import phonenumbers


def normalise_phone(raw: str, country: str) -> str | None:
    """E.164 form (+2376XXXXXXXX), or None if the number is not valid for that country or any other."""
    try:
        parsed = phonenumbers.parse(raw, country)
    except phonenumbers.NumberParseException:
        return None
    if not phonenumbers.is_valid_number(parsed):
        return None
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


def display_phone(e164: str) -> str:
    """International format for showing to people, e.g. +237 6 90 00 01 02."""
    return phonenumbers.format_number(
        phonenumbers.parse(e164, None), phonenumbers.PhoneNumberFormat.INTERNATIONAL
    )


def whatsapp_url(e164: str) -> str:
    return f"https://wa.me/{e164.lstrip('+')}"
