"""The HTML layout shared by every email: header, one message, footer.

Email clients ignore most modern CSS, so this uses tables and inline styles. It has no
images, so nothing is blocked or tracked. Every value is escaped here.
"""

from dataclasses import dataclass
from html import escape

from app.config import get_settings

NAVY = "#101b30"
GOLD = "#e7c16f"
ACCENT = "#8a6417"
MUTED = "#56657f"
LINE = "#e1e7f0"
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"


@dataclass(frozen=True)
class Content:
    heading: str
    paragraphs: tuple[str, ...]
    note: str
    action: tuple[str, str] | None = None
    """Button label and address."""
    code: str | None = None


def _p(text: str, *, size: int = 16, color: str = NAVY, top: int = 16) -> str:
    body = escape(text).replace("\n", "<br>")
    return (
        f'<p style="margin:{top}px 0 0;font-size:{size}px;line-height:1.6;color:{color}">{body}</p>'
    )


def _row(inner: str, style: str) -> str:
    return f'<tr><td style="{style}">{inner}</td></tr>'


def render(content: Content) -> str:
    origin = escape(get_settings().public_origin)
    header = (
        f'<a href="{origin}" style="text-decoration:none;font-size:22px;font-weight:800;'
        f'letter-spacing:1px;color:#ffffff">RISE <span style="color:{GOLD}">20</span></a>'
    )
    main = (
        f'<h1 style="margin:0;font-size:26px;line-height:1.25;color:{NAVY}">'
        f"{escape(content.heading)}</h1>"
    )
    main += "".join(_p(text) for text in content.paragraphs)
    if content.code is not None:
        main += (
            '<p style="margin:28px 0 0;font-size:38px;font-weight:700;letter-spacing:8px;'
            f'color:{NAVY}">{escape(content.code)}</p>'
        )
    if content.action is not None:
        label, url = content.action
        href = escape(url)
        main += (
            f'<p style="margin:30px 0 0"><a href="{href}" style="display:inline-block;'
            f"background:{NAVY};color:#ffffff;text-decoration:none;font-weight:600;font-size:16px;"
            f'padding:14px 30px;border-radius:999px">{escape(label)}</a></p>'
        )
    main += _p(content.note, size=14, color=MUTED, top=28)
    if content.action is not None:
        href = escape(content.action[1])
        main += (
            f'<p style="margin:16px 0 0;font-size:12px;line-height:1.6;color:{MUTED};'
            'word-break:break-all">Button not working? Paste this address into your browser:<br>'
            f'<a href="{href}" style="color:{ACCENT}">{href}</a></p>'
        )
    footer = (
        f'<p style="margin:0;font-size:13px;font-weight:700;color:{NAVY}">RISE 20</p>'
        + _p("A private member community.", size=13, color=MUTED, top=4)
        + _p(
            "Sent by RISE 20. We will never ask for your password by email.",
            size=12,
            color=MUTED,
            top=12,
        )
        + f'<p style="margin:12px 0 0;font-size:12px"><a href="{origin}" '
        f'style="color:{ACCENT}">Visit RISE 20</a></p>'
    )
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{escape(content.heading)}</title></head>"
        f'<body style="margin:0;padding:0;background:#ffffff;font-family:{SANS}">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0">'
        '<tr><td align="center">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        'style="max-width:560px;text-align:left">'
        + _row(header, f"background:{NAVY};padding:24px 32px;border-bottom:3px solid {GOLD}")
        + _row(main, "padding:40px 32px")
        + _row(footer, f"padding:24px 32px 40px;border-top:1px solid {LINE}")
        + "</table></td></tr></table></body></html>"
    )
