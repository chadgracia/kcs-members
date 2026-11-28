"""Squarespace orders CSV export -> ticket line items.

Columns used (header match is case-insensitive): Order ID, Email, Lineitem name,
Lineitem quantity, Lineitem sku, Lineitem variant, Financial Status.
Squarespace repeats one row per line item; when a continuation row leaves Email blank,
the order's email from its earlier row is used. The line index (0, 1, ...) within an order
plus the order ID identify a line item for dedupe on re-upload.
"""
import csv
import io
import re

SKIP_STATUS = re.compile(r"refund|void|cancel", re.I)
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def product_key(name, sku, variant):
    sku = (sku or "").strip()
    if sku:
        return "sku:" + sku.lower()
    base = re.sub(r"\s+", " ", (name or "").strip())
    v = re.sub(r"\s+", " ", (variant or "").strip())
    return "name:" + (base + (" | " + v if v else "")).lower()


def product_label(name, sku, variant):
    label = (name or "").strip()
    if (variant or "").strip():
        label += " — " + variant.strip()
    if (sku or "").strip():
        label += f" (SKU {sku.strip()})"
    return label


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
    missing = [n for n, c in (("Order ID", c_id), ("Email", c_email), ("Lineitem name", c_name)) if not c]
    if missing:
        return [], ["Missing column(s): " + ", ".join(missing) + ". Upload the Orders export from Squarespace (Commerce → Orders → Download CSV)."]

    lines, problems, order_email, order_idx, order_status = [], [], {}, {}, {}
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
        idx = order_idx.get(oid, 0)
        order_idx[oid] = idx + 1
        try:
            qty = int(float((row.get(c_qty) or "1").strip() or "1")) if c_qty else 1
        except ValueError:
            qty = 1
        sku, var = (row.get(c_sku) or "") if c_sku else "", (row.get(c_var) or "") if c_var else ""
        skipped = ""
        if SKIP_STATUS.search(status):
            skipped = "refunded"
        elif not EMAIL_RE.match(email):
            skipped = "no_email"
            problems.append(f"Row {i}: order {oid} has no valid email.")
        elif qty < 1:
            skipped = "zero_qty"
        lines.append({"orderId": oid, "line": idx, "email": email, "qty": max(qty, 0),
                      "key": product_key(name, sku, var), "label": product_label(name, sku, var), "skipped": skipped})
    return lines, problems
