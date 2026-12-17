"""The one layout every email uses, as HTML and as plain text."""

from dataclasses import dataclass
from html import escape


@dataclass(frozen=True, slots=True)
class EmailContent:
    """What one email says. Never put text typed by a user in it: anyone can enter a
    stranger's address, so it would let them send their own words from our domain.
    """

    subject: str
    heading: str
    paragraphs: tuple[str, ...]
    button_label: str
    button_url: str
    footer: str


def render_text(content: EmailContent) -> str:
    """Return the plain-text version."""
    return "\n\n".join(
        (
            content.heading,
            *content.paragraphs,
            f"{content.button_label}:\n{content.button_url}",
            content.footer,
            "Spendnice",
        )
    )


def render_html(content: EmailContent, *, logo_url: str) -> str:
    """Return the HTML version. Email apps ignore stylesheets, so styles are inline.

    Colours are the light Sage tokens (DESIGN_SYSTEM.md §1).
    """
    body_style = "margin:0 0 16px;font-size:15px;line-height:22px;color:#4c5f59"
    paragraphs = "".join(
        f'<p style="{body_style}">{escape(text)}</p>' for text in content.paragraphs
    )
    url = escape(content.button_url)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<title>{escape(content.subject)}</title>
</head>
<body style="margin:0;background:#e2efe9;font-family:'DM Sans',Arial,sans-serif">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#e2efe9">
<tr><td align="center" style="padding:32px 16px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"
 style="max-width:480px;background:#ffffff;border-radius:20px">
<tr><td style="padding:32px">
<img src="{escape(logo_url)}" alt="Spendnice" height="32"
 style="display:block;height:32px;width:auto;margin:0 0 24px;font-size:20px;color:#1c2a26">
<h1 style="margin:0 0 16px;font-size:24px;line-height:30px;color:#1c2a26">
{escape(content.heading)}</h1>
{paragraphs}
<a href="{url}" style="display:inline-block;margin:8px 0 24px;padding:12px 24px;border-radius:999px;
background:#2f7a6a;color:#ffffff;font-size:15px;font-weight:600;text-decoration:none">
{escape(content.button_label)}</a>
<p style="margin:0 0 16px;font-size:13px;line-height:18px;color:#53655f">Button not working?
Copy this link into your browser:<br>
<a href="{url}" style="color:#2f7a6a;word-break:break-all">{url}</a></p>
<p style="margin:0;font-size:13px;line-height:18px;color:#53655f">{escape(content.footer)}</p>
</td></tr>
</table>
</td></tr>
</table>
</body>
</html>
"""
