"""Screen Test / «Кінопроби» (Chad 2026-12-28): ten films a day "audition" for the KCS screen on /future.

Why: a public "Most wanted" row with heart counts keeps whoever is ahead in front (people follow the row and the number).
Here every member gets their own random ten, sees no counts and no names, and a film is ranked by the SHARE of members
who said yes among those who answered, never by the total.

Items (all under the member, so they go with the account):
  MEMBER#<sub>  STDAY#<Kyiv date>   the films dealt that day {slugs}; written once, so a refresh can't reroll
  MEMBER#<sub>  STEST#<slug>        the answer {want: bool, at}      GSI1: SCREENTEST / <slug>#<sub>
"""
import random

from boto3.dynamodb.conditions import Key

from kcs import store

DAILY = 10          # films per member per day
MIN_ANSWERS = 8     # answers a film needs before it is ranked
MIN_HEARTS = 3      # members' hearts that put a film on the shortlist without the owner's heart or a suggestion


def answers_all():
    """[(slug, sub, want)] for every answer."""
    out = []
    for it in store._query_all(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq("SCREENTEST")):
        slug, sub = it["GSI1SK"].rsplit("#", 1)
        out.append((slug, sub, bool(it["want"])))
    return out


def mine(sub):
    return {it["SK"][6:]: bool(it["want"]) for it in store._query_all(
        KeyConditionExpression=Key("PK").eq(f"MEMBER#{sub}") & Key("SK").begins_with("STEST#"))}


def answer(sub, slug, want):
    """want True / False; None takes the answer back."""
    key = {"PK": f"MEMBER#{sub}", "SK": f"STEST#{slug}"}
    if want is None:
        store.table().delete_item(Key=key)
    else:
        store.table().put_item(Item=dict(key, want=want, at=store.now_iso(), GSI1PK="SCREENTEST", GSI1SK=f"{slug}#{sub}"))


def dealt(sub, day):
    it = store.table().get_item(Key={"PK": f"MEMBER#{sub}", "SK": f"STDAY#{day}"}).get("Item")
    return list(it["slugs"]) if it else None


def pick(slugs, answered_n, n=DAILY, rng=random):
    """n films, fewest answers so far first, at random among equals, in random order: every film gets a fair number of looks."""
    slugs = sorted(slugs)
    rng.shuffle(slugs)
    slugs.sort(key=lambda s: answered_n.get(s, 0))  # stable: ties keep the random order
    out = slugs[:n]
    rng.shuffle(out)
    return out


def deal(sub, day, slugs):
    """Save today's films. Two tabs at once: the first one wins."""
    try:
        store.table().put_item(Item={"PK": f"MEMBER#{sub}", "SK": f"STDAY#{day}", "slugs": slugs, "at": store.now_iso()},
                               ConditionExpression="attribute_not_exists(PK)")
        return slugs
    except Exception as e:
        if not store._is_conditional_fail(e):
            raise
        return dealt(sub, day) or slugs


def tally(answers, counted):
    """{slug: [yes, answers]} from the members in `counted` only."""
    out = {}
    for slug, sub, want in answers:
        if sub in counted:
            t = out.setdefault(slug, [0, 0])
            t[0] += want
            t[1] += 1
    return out
