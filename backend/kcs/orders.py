"""Squarespace orders CSV export -> ticket line items.

Columns used (header match is case-insensitive): Order ID, Email, Lineitem name,
Lineitem quantity, Financial Status, Cancelled at.
Squarespace puts the 2nd+ line items of an order on extra rows with the same Order ID but
EMPTY Email / Financial Status / Cancelled at: those are forward-filled from the order's first row.
Products are keyed by the exact Lineitem name (whitespace and quotes normalised), NEVER by SKU:
Squarespace reuses SKUs when a product is renamed (SQ0440235 = two different screenings).
The line index (0, 1, ...) within an order plus the order ID identify a line item for dedupe.
"""
import csv
import io
import re

SKIP_STATUS = re.compile(r"refund|void|cancel", re.I)
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


QUOTES = str.maketrans({"\u2018": "'", "\u2019": "'", "\u02bc": "'", "\u201c": '"', "\u201d": '"', "\u00a0": " "})


def norm_name(name):
    """Exact product name, with whitespace collapsed and curly quotes straightened (case-insensitive)."""
    return re.sub(r"\s+", " ", (name or "").translate(QUOTES).strip()).lower()


def product_key(name, sku=None, variant=None):
    return "name:" + norm_name(name)


def product_label(name, sku=None, variant=None):
    return re.sub(r"\s+", " ", (name or "").strip())


def parse(text):
    """Returns (lines, problems). Each line: orderId, line, email, qty, key, label, skipped (reason or '')."""
    text = text.lstrip("﻿")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return [], ["The file is empty."]
    cols = {re.sub(r"\s+", " ", (h or "").strip().lower()): h for h in reader.fieldnames}

    def col(*names):
        for n in names:
            if n in cols:
                return cols[n]
        return None

    c_id, c_email = col("order id", "order number", "order #"), col("email", "customer email")
    c_name, c_qty = col("lineitem name", "line item name", "product name"), col("lineitem quantity", "line item quantity", "quantity")
    c_sku, c_var = col("lineitem sku", "line item sku", "sku"), col("lineitem variant", "line item variant", "variant")
    c_status = col("financial status", "payment status")
    c_cancel = col("cancelled at", "canceled at")
    c_price, c_cur, c_paid = col("lineitem price", "line item price"), col("currency"), col("paid at", "created at")
    missing = [n for n, c in (("Order ID", c_id), ("Email", c_email), ("Lineitem name", c_name)) if not c]
    if missing:
        return [], ["Missing column(s): " + ", ".join(missing) + ". Upload the Orders export from Squarespace (Commerce → Orders → Download CSV)."]

    lines, problems, order_email, order_idx, order_status, order_cancel = [], [], {}, {}, {}, {}
    order_cur, order_paid = {}, {}
    for i, row in enumerate(reader, start=2):
        oid = (row.get(c_id) or "").strip()
        name = (row.get(c_name) or "").strip()
        if not oid or not name:
            continue
        email = (row.get(c_email) or "").strip().lower() or order_email.get(oid, "")
        order_email.setdefault(oid, email)
        status = (row.get(c_status) or "").strip() if c_status else ""
        if status:
            order_status[oid] = status
        status = status or order_status.get(oid, "")
        cancelled = (row.get(c_cancel) or "").strip() if c_cancel else ""
        if cancelled:
            order_cancel[oid] = cancelled
        cancelled = cancelled or order_cancel.get(oid, "")
        idx = order_idx.get(oid, 0)
        order_idx[oid] = idx + 1
        try:
            qty = int(float((row.get(c_qty) or "1").strip() or "1")) if c_qty else 1
        except ValueError:
            qty = 1
        sku, var = (row.get(c_sku) or "") if c_sku else "", (row.get(c_var) or "") if c_var else ""
        cur = ((row.get(c_cur) or "").strip().lower() if c_cur else "") or order_cur.get(oid, "")
        order_cur.setdefault(oid, cur)
        paid = ((row.get(c_paid) or "").strip() if c_paid else "") or order_paid.get(oid, "")
        order_paid.setdefault(oid, paid)
        price = (row.get(c_price) or "").strip() if c_price else ""
        skipped = ""
        if SKIP_STATUS.search(status) or cancelled:
            skipped = "refunded"
        elif not EMAIL_RE.match(email):
            skipped = "no_email"
            problems.append(f"Row {i}: order {oid} has no valid email.")
        elif qty < 1:
            skipped = "zero_qty"
        lines.append({"orderId": oid, "line": idx, "email": email, "qty": max(qty, 0),
                      "key": product_key(name, sku, var), "label": product_label(name, sku, var), "skipped": skipped,
                      "price": price, "currency": cur, "paidAt": paid})
    return lines, problems
