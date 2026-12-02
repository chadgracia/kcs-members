"""Plain-text email through SES (from MAIL_FROM, no-reply@kyivcinemasociety.org). Best effort: a failure logs one line
(no addresses, no content) and returns False; it never fails the request."""
import os

_ses = None


def client():
    global _ses
    if _ses is None:
        import boto3
        _ses = boto3.client("ses")
    return _ses


def send(to, subject, text, kind="mail"):
    sender = os.environ.get("MAIL_FROM", "")
    if not sender or not to:
        print(f"mail: {kind} skipped (no sender or recipient)")
        return False
    try:
        client().send_email(Source=sender, Destination={"ToAddresses": [to]},
                            Message={"Subject": {"Data": subject, "Charset": "UTF-8"},
                                     "Body": {"Text": {"Data": text, "Charset": "UTF-8"}}})
        return True
    except Exception as e:  # noqa: BLE001 - best effort
        print(f"mail: {kind} failed: {type(e).__name__}")
        return False
