"""Plain-text (optionally + HTML) email through SES (from MAIL_FROM, no-reply@kyivcinemasociety.org). Best effort: a failure logs one line
(no addresses, no content) and returns False; it never fails the request."""
import os

_ses = None
# Chad's standing rule (2026-12-03): nothing Claude, a workflow, a test or a script runs may email members. While
# `_only` is set (ops requests: event kcsQuiet, or a script run with KCS_OPS=1), every recipient outside it is held.
_only = None
SIMULATOR = "success@simulator.amazonses.com"  # SES mailbox simulator: no real inbox


def restrict(allowed):
    """Allow only these recipients (lowercased) until restrict(None)."""
    global _only
    _only = None if allowed is None else {a.strip().lower() for a in allowed if a}


def client():
    global _ses
    if _ses is None:
        import boto3
        _ses = boto3.client("ses")
    return _ses


def send(to, subject, text, kind="mail", html=None, reply_to=""):
    """reply_to: optional Reply-To (ticket emails -> the ticket-support admin). From stays MAIL_FROM."""
    sender = os.environ.get("MAIL_FROM", "")
    if not sender or not to:
        print(f"mail: {kind} skipped (no sender or recipient)")
        return False
    if _only is not None and to.strip().lower() not in _only:
        print(f"mail: {kind} held (ops request: only the admin address may be emailed)")
        return False
    if html is None:  # every plain-text email also gets the branded HTML version (kcs/mailhtml.py)
        try:
            from . import mailhtml
            html = mailhtml.from_text(subject, text, os.environ.get("SITE_URL", ""))
        except Exception as e:  # noqa: BLE001 - plain text still goes
            print(f"mail: {kind} html skipped: {type(e).__name__}")
            html = None
    try:
        extra = {"ReplyToAddresses": [reply_to]} if reply_to else {}
        r = client().send_email(Source=sender, Destination={"ToAddresses": [to]}, **extra,
                            Message={"Subject": {"Data": subject, "Charset": "UTF-8"},
                                     "Body": {"Text": {"Data": text, "Charset": "UTF-8"},
                                              **({"Html": {"Data": html, "Charset": "UTF-8"}} if html else {})}})
        print(f"mail: {kind} accepted {r.get('MessageId', '')}")  # SES message id only (no address), to trace delivery
        return True
    except Exception as e:  # noqa: BLE001 - best effort
        print(f"mail: {kind} failed: {type(e).__name__}")
        return False


def send_raw(to, raw, kind="newsletter", config_set=""):
    """A ready-made MIME message (newsletter) from NEWS_FROM through the newsletter configuration set. Same `_only` rule.
    Returns the SES message id, or "" when held / failed."""
    sender = os.environ.get("NEWS_FROM", "")
    if not sender or not to:
        print(f"mail: {kind} skipped (no sender or recipient)")
        return ""
    if _only is not None and to.strip().lower() not in _only:
        print(f"mail: {kind} held (ops request: only the admin address may be emailed)")
        return ""
    kw = {"Source": sender, "Destinations": [to], "RawMessage": {"Data": raw}}
    if config_set:
        kw["ConfigurationSetName"] = config_set
    try:
        mid = client().send_raw_email(**kw).get("MessageId", "")
        print(f"mail: {kind} accepted {mid}")
        return mid
    except Exception as e:  # noqa: BLE001 - best effort
        print(f"mail: {kind} failed: {type(e).__name__}")
        return ""
