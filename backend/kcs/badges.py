"""Badge tiers: the highest tier whose `min` <= credits."""


def validate(tiers):
    """Returns (clean tiers, error code or None)."""
    if not isinstance(tiers, list) or not 1 <= len(tiers) <= 12:
        return None, "tiers_count"
    out, seen = [], set()
    for t in tiers:
        try:
            m = int(t.get("min"))
        except (TypeError, ValueError, AttributeError):
            return None, "tier_min"
        en = str(t.get("en") or "").strip()[:40]
        uk = str(t.get("uk") or "").strip()[:40]
        if m < 1 or m > 100000 or m in seen or not en:
            return None, "tier_min" if (m < 1 or m in seen) else "tier_name"
        seen.add(m)
        out.append({"min": m, "en": en, "uk": uk})
    return sorted(out, key=lambda t: t["min"]), None


def status(total, tiers):
    tiers = sorted(tiers, key=lambda t: t["min"])
    current = None
    nxt = None
    for t in tiers:
        if total >= t["min"]:
            current = t
        elif nxt is None:
            nxt = t
    return {"total": total, "tier": current, "next": nxt}
