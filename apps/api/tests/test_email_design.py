"""Every email has a designed HTML version beside its plain text."""

from app.mail import templates
from app.mail.sender import build_message

LINK = "https://rise.example.test/reset-password?token=abc&x=1"


def _all() -> list[templates.Email]:
    to = "member@example.test"
    return [
        templates.verify_email(to, LINK, 24),
        templates.already_registered(to, LINK),
        templates.otp_login(to, "482913", 10),
        templates.reset_password(to, "Ada", LINK, 30),
        templates.password_changed(to, "Ada"),
        templates.notification(to, "Ada", "New group", "You joined a group.", LINK),
    ]


def test_every_email_has_header_footer_and_plain_text() -> None:
    for mail in _all():
        assert mail.text
        assert mail.html is not None
        assert "RISE" in mail.html
        assert "<h1" in mail.html
        assert "Sent by RISE 20" in mail.html


def test_the_action_link_is_a_button_and_is_escaped() -> None:
    html = templates.reset_password("member@example.test", "Ada", LINK, 30).html or ""
    assert 'href="https://rise.example.test/reset-password?token=abc&amp;x=1"' in html
    assert "Choose a new password" in html


def test_member_typed_text_cannot_inject_markup() -> None:
    mail = templates.notification(
        "member@example.test", "<b>Eve</b>", "<img src=x>", "<script>x</script>", LINK
    )
    html = mail.html or ""
    for markup in ("<b>Eve", "<img", "<script"):
        assert markup not in html
    assert "&lt;script&gt;" in html


def test_message_is_sent_as_text_with_an_html_alternative() -> None:
    message = build_message(templates.otp_login("member@example.test", "482913", 10), "a@b.test")
    assert message.get_content_type() == "multipart/alternative"
    assert [part.get_content_type() for part in message.iter_parts()] == ["text/plain", "text/html"]
