"""Small KCS-branded HTML email pieces (ticket email for guests, morning-after email). Inline styles only."""
import html
import re

FONT = "'IBM Plex Mono',Menlo,Consolas,monospace"


def esc(v):
    return html.escape(str(v or ""), quote=True)


def para(text):
    """Plain text -> paragraphs (blank line = new paragraph, single newline = <br>), escaped."""
    out = []
    for block in str(text or "").strip().split("\n\n"):
        if block.strip():
            out.append('<p style="margin:0 0 14px">' + "<br>".join(link(esc(x)) for x in block.strip().split("\n")) + "</p>")
    return "".join(out)


def link(escaped):
    """Make https:// URLs in already-escaped text clickable."""
    return re.sub(r"(https://[^\s<]+)", r'<a href="\1" style="color:#0F64A0">\1</a>', escaped)


def button(label, href, light=False):
    style = ("background:#ffffff;color:#1f1f1f;border:1px solid #747775" if light else "background:#000000;color:#8EB6DC;border:1px solid #000")
    return (f'<a href="{esc(href)}" style="display:inline-block;{style};padding:11px 18px;text-decoration:none;'
            f'font-family:{FONT};font-size:15px;font-weight:600;margin:4px 6px 4px 0">{esc(label)}</a>')


def box(inner):
    return f'<div style="border:2px solid #8EB6DC;background:#F3F7FB;padding:16px 18px;margin:18px 0">{inner}</div>'


def bullets(items):
    return '<ul style="margin:6px 0 12px;padding-left:20px">' + "".join(f'<li style="margin:3px 0">{esc(x)}</li>' for x in items) + "</ul>"


def shell(title, parts, site, footer=""):
    """parts: list of HTML blocks (one per language), separated by a rule."""
    sep = '<hr style="border:0;border-top:2px solid #8EB6DC;margin:28px 0">'
    return (f'<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f'<title>{esc(title)}</title></head><body style="margin:0;padding:0;background:#EAEAEE">'
            '<div style="max-width:600px;margin:0 auto;background:#ffffff">'
            f'<div style="background:#8EB6DC;padding:18px 24px"><a href="{esc(site)}" style="color:#000;text-decoration:none;'
            'font-family:Georgia,\'Times New Roman\',serif;font-size:22px;font-weight:600">Kyiv Cinema Society</a></div>'
            f'<div style="padding:24px;font-family:{FONT};font-size:15px;line-height:1.55;color:#000">' + sep.join(parts) + "</div>"
            + (f'<div style="padding:14px 24px;background:#EAEAEE;font-family:{FONT};font-size:12px;color:#444">{footer}</div>' if footer else "")
            + "</div></body></html>")
