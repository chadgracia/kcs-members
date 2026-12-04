"""KCS-branded HTML email pieces, shared by every site email (newsletter, ticket, morning-after, RSVP, waiting list, ...).
Look = the old Mailchimp newsletters (Chad 2026-12-04): Arial / Helvetica, sage-cream page #eaece2, white card, warm tan
#d2c3b1 header band and dividers, dark green #2f481b headings and pill buttons, 16px text, line-height 1.5.
Inline styles only (email clients drop <style>). Ukrainian lines are smaller and grey."""
import html
import re

FONT = "Arial,'Helvetica Neue',Helvetica,sans-serif"
PAGE, CARD, TAN, GREEN, GREY, SOFT = "#eaece2", "#ffffff", "#d2c3b1", "#2f481b", "#6b6b6b", "#f4efe8"
TELEGRAM_GROUP = "https://t.me/kyivcinema"


def esc(v):
    return html.escape(str(v or ""), quote=True)


def link(escaped):
    """Make https:// URLs in already-escaped text clickable."""
    return re.sub(r"(https://[^\s<]+)", rf'<a href="\1" style="color:{GREEN};text-decoration:underline">\1</a>', escaped)


def para(text, uk=False):
    """Plain text -> paragraphs (blank line = new paragraph, single newline = <br>), escaped. uk = smaller grey."""
    style = f"margin:0 0 12px;font-size:14px;color:{GREY}" if uk else "margin:0 0 14px"
    out = []
    for block in re.split(r"\n\s*\n", str(text or "").replace("\r\n", "\n").strip()):
        if block.strip():
            out.append(f'<p style="{style}">' + "<br>".join(link(esc(x)) for x in block.strip().split("\n")) + "</p>")
    return "".join(out)


def uk(text):
    """One smaller grey Ukrainian line under its English counterpart."""
    return f'<p style="margin:-8px 0 14px;font-size:14px;line-height:1.45;color:{GREY}">{esc(text)}</p>'


def h2(en, uk_text=""):
    return (f'<h2 style="margin:28px 0 4px;font-family:{FONT};font-size:22px;line-height:1.25;color:{GREEN};font-weight:bold">{esc(en)}</h2>'
            + (f'<p style="margin:0 0 14px;font-size:14px;color:{GREY}">{esc(uk_text)}</p>' if uk_text else ""))


def button(label, href, small=False, light=False):
    """Pill button: 2px solid green, green fill, white 16px text (small = 14px, less padding)."""
    pad, size = ("10px 20px", "14px") if small else ("16px 28px", "16px")
    fill, color = ("#ffffff", GREEN) if light else (GREEN, "#ffffff")
    return (f'<a href="{esc(href)}" style="display:inline-block;background:{fill};color:{color};border:2px solid {GREEN};'
            f'border-radius:50px;padding:{pad};font-family:{FONT};font-size:{size};font-weight:bold;line-height:1.2;'
            f'text-decoration:none;margin:6px 6px 6px 0">{esc(label)}</a>')


def text_link(label, href):
    return f'<a href="{esc(href)}" style="color:{GREEN};font-weight:bold;text-decoration:underline">{esc(label)}</a>'


def box(inner):
    """Soft tan block."""
    return (f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="border-collapse:collapse;margin:24px 0">'
            f'<tr><td style="background:{SOFT};border-top:3px solid {TAN};padding:20px 22px">{inner}</td></tr></table>')


def divider():
    return f'<hr style="border:0;border-top:1px solid {TAN};margin:24px 0">'


def bullets(items):
    return '<ul style="margin:6px 0 14px;padding-left:20px">' + "".join(f'<li style="margin:4px 0">{esc(x)}</li>' for x in items) + "</ul>"


def img(src, alt, w, h, style=""):
    """Absolute https image with width/height and alt (Apple Mail / Gmail need explicit sizes; never relative)."""
    return (f'<img src="{esc(src)}" alt="{esc(alt)}" width="{w}" height="{h}" '
            f'style="display:block;border:0;outline:none;text-decoration:none;width:{w}px;max-width:100%;height:auto;{style}">')


def footer(site, unsub=""):
    parts = []
    if unsub:
        parts.append(f'You get this because you subscribed to Kyiv Cinema Society news. <a href="{unsub}" style="color:{GREY}">Unsubscribe</a>'
                     f' · Ви підписалися на новини Kyiv Cinema Society. <a href="{unsub}" style="color:{GREY}">Відписатися</a>')
    parts.append(f'<a href="{esc(site)}" style="color:{GREY}">members.kyivcinemasociety.org</a> · '
                 f'<a href="{TELEGRAM_GROUP}" style="color:{GREY}">Telegram: t.me/kyivcinema</a>')
    return "".join(f'<p style="margin:0 0 6px">{p}</p>' for p in parts)


def shell(title, parts, site, footer_html="", intro="", footer=None):
    """Full email: tan header band with "Kyiv Cinema Society" + optional one-line intro, white card with the parts
    (a list of HTML blocks, joined by a tan divider), small grey footer. `footer` (old name) = footer_html."""
    if footer is not None and not footer_html:
        footer_html = footer
    foot = footer_html or globals()["footer"](site)
    return ('<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta name="x-apple-disable-message-reformatting"><title>{esc(title)}</title></head>'
            f'<body style="margin:0;padding:0;background:{PAGE};-webkit-text-size-adjust:100%">'
            f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:{PAGE}"><tr><td align="center" style="padding:16px 8px">'
            f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:600px;background:{CARD}">'
            f'<tr><td style="background:{TAN};padding:22px 24px;font-family:{FONT}">'
            f'<a href="{esc(site)}" style="color:{GREEN};text-decoration:none;font-size:26px;font-weight:bold;letter-spacing:-0.5px">Kyiv Cinema Society</a>'
            + (f'<p style="margin:6px 0 0;font-size:15px;color:#3b3b3b">{esc(intro)}</p>' if intro else "") +
            '</td></tr>'
            f'<tr><td style="padding:24px;font-family:{FONT};font-size:16px;line-height:1.5;color:#222222">' + divider().join(parts) + '</td></tr>'
            f'<tr><td style="padding:16px 24px 20px;border-top:1px solid {TAN};font-family:{FONT};font-size:12px;line-height:1.5;color:{GREY}">{foot}</td></tr>'
            '</table></td></tr></table></body></html>')


def from_text(subject, text, site):
    """Branded HTML for a plain-text email: sections split by a line "---"; the first is English, later ones (Ukrainian)
    are smaller and grey. URLs become links."""
    secs = [x.strip() for x in re.split(r"\n-{3,}\n", str(text or "")) if x.strip()]
    if not secs:
        return ""
    parts = [para(secs[0])] + [para(x, uk=True) for x in secs[1:]]
    return shell(subject, parts, site)
