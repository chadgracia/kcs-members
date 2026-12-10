"""'What to bring' list for private (Intermission) screenings (Chad 2026-12-10).

Chad always orders the main dish; guests bring sides / drinks / sweets. Per screening he ticks what he needs (and how
many of each) from a fixed catalog (every item costs under about $10 in Kyiv), can add his own items, and writes a short
note ("I'll be serving Moroccan-inspired food..."). Approved guests pick ONE item each; a picked slot disappears for
everyone else. Never emails anyone by itself.

Items (single table):
  BRINGCONF       <sid>               {items: {itemId: qty}, custom: {itemId: label}, note, at, by}
  BRING#<sid>     <itemId>#<n>        one claimed slot {sub, at}   (n = 1..qty)
  MEMBER#<sub>    BRING#<sid>         the member's pick {item, slot, at}  (one per member per screening)
A claim writes both in one transaction (conditional on neither existing), so two people can never take the same slot
and nobody can take two.
"""
import os
import re

from boto3.dynamodb.conditions import Key

from kcs import store

MAX_QTY = 6
MAX_CUSTOM = 12
MAX_NOTE = 600
MAX_LABEL = 60

# (category id, EN, UK, [(item id, EN, UK), ...]). Keep ids stable: claims and saved lists refer to them.
CATALOG = [
    ("drinks", "Drinks", "Напої", [
        ("red-wine", "Red wine (1 bottle)", "Червоне вино (1 пляшка)"),
        ("white-wine", "White wine (1 bottle)", "Біле вино (1 пляшка)"),
        ("rose-wine", "Rosé wine (1 bottle)", "Рожеве вино (1 пляшка)"),
        ("sparkling-wine", "Sparkling wine: prosecco or cava (1 bottle)", "Ігристе вино: просеко або кава (1 пляшка)"),
        ("beer", "Beer (4 bottles or cans)", "Пиво (4 пляшки або банки)"),
        ("cider", "Cider (4 bottles or cans)", "Сидр (4 пляшки або банки)"),
        ("cola", "Cola (1.5 l)", "Кола (1,5 л)"),
        ("lemonade", "Lemonade or other soda (1.5 l)", "Лимонад чи інша газована вода (1,5 л)"),
        ("sparkling-water", "Sparkling water (2 bottles)", "Газована вода (2 пляшки)"),
        ("still-water", "Still water (2 bottles)", "Негазована вода (2 пляшки)"),
        ("juice", "Juice (1 l)", "Сік (1 л)"),
        ("tonic", "Tonic water (1 l)", "Тонік (1 л)"),
        ("ice", "Bag of ice", "Пакет льоду"),
    ]),
    ("bread", "Bread & crackers", "Хліб і крекери", [
        ("baguette", "Baguette", "Багет"),
        ("loaf", "Loaf of good bread", "Буханець гарного хліба"),
        ("flatbread", "Pita or flatbread", "Піта або лаваш"),
        ("crackers", "Crackers", "Крекери"),
        ("breadsticks", "Breadsticks (grissini)", "Хлібні палички (гріссіні)"),
    ]),
    ("cheese", "Cheese & deli", "Сири й закуски", [
        ("hard-cheese", "Hard cheese", "Твердий сир"),
        ("soft-cheese", "Soft cheese (brie or camembert)", "Мʼякий сир (брі або камамбер)"),
        ("goat-cheese", "Goat cheese", "Козячий сир"),
        ("feta", "Feta or bryndza", "Фета або бринза"),
        ("salami", "Salami or cured meat", "Салямі чи вʼялене мʼясо"),
    ]),
    ("dips", "Dips, olives & spreads", "Соуси, оливки й намазки", [
        ("hummus", "Hummus", "Хумус"),
        ("olives", "Olives", "Оливки"),
        ("yogurt-dip", "Tzatziki or yogurt dip", "Дзадзикі або йогуртовий соус"),
        ("baba-ganoush", "Baba ganoush or eggplant spread", "Баба гануш або ікра з баклажанів"),
        ("salsa", "Salsa", "Сальса"),
        ("pickles", "Pickles", "Мариновані огірки й овочі"),
    ]),
    ("snacks", "Snacks", "Снеки", [
        ("chips", "Chips / crisps", "Чипси"),
        ("nuts", "Nuts", "Горіхи"),
        ("pretzels", "Pretzels", "Брецелі"),
        ("popcorn", "Popcorn", "Попкорн"),
        ("dried-fruit", "Dates or dried fruit", "Фініки або сухофрукти"),
    ]),
    ("fresh", "Fruit & vegetables", "Фрукти й овочі", [
        ("grapes", "Grapes", "Виноград"),
        ("fruit", "Seasonal fruit (oranges, apples, pears…)", "Сезонні фрукти (апельсини, яблука, груші…)"),
        ("berries", "Berries", "Ягоди"),
        ("tomatoes", "Cherry tomatoes", "Помідори чері"),
        ("veg-sticks", "Cucumbers, carrots or peppers for dipping", "Огірки, морква чи перець для соусів"),
        ("salad", "Green salad (ready to serve)", "Зелений салат (готовий)"),
        ("lemons", "Lemons and limes", "Лимони й лайми"),
        ("herbs", "Fresh herbs (mint, parsley, coriander)", "Свіжа зелень (мʼята, петрушка, кінза)"),
    ]),
    ("sweets", "Sweets", "Солодке", [
        ("dark-chocolate", "Dark chocolate", "Чорний шоколад"),
        ("milk-chocolate", "Milk chocolate", "Молочний шоколад"),
        ("candy", "Sweets / candy", "Цукерки"),
        ("cookies", "Cookies or biscuits", "Печиво"),
        ("small-cake", "Small cake or tart", "Невеликий торт або тарт"),
        ("pastries", "Pastries", "Тістечка або випічка"),
        ("halva", "Halva or Turkish delight", "Халва або рахат-лукум"),
        ("baklava", "Baklava", "Пахлава"),
        ("ice-cream", "Ice cream", "Морозиво"),
    ]),
    ("table", "For the table", "Для столу", [
        ("napkins", "Napkins", "Серветки"),
    ]),
]
ITEMS = {i: {"en": en, "uk": uk, "cat": c} for c, _, _, items in CATALOG for i, en, uk in items}
CUSTOM_RE = re.compile(r"^c-[0-9a-f]{6}$")


def catalog_view():
    return [{"id": c, "en": en, "uk": uk, "items": [{"id": i, "en": e, "uk": u} for i, e, u in items]} for c, en, uk, items in CATALOG]


# ---------------- per-screening list ----------------

def get_conf(sid):
    it = store.table().get_item(Key={"PK": "BRINGCONF", "SK": sid}).get("Item") or {}
    return {"items": {k: int(v) for k, v in (it.get("items") or {}).items()}, "custom": dict(it.get("custom") or {}),
            "note": it.get("note", "") or ""}


def put_conf(sid, items, custom, note, by):
    store.table().put_item(Item={"PK": "BRINGCONF", "SK": sid, "items": items, "custom": custom, "note": note,
                                 "at": store.now_iso(), "by": by})


def new_custom_id():
    return "c-" + os.urandom(3).hex()


def label(conf, item_id, lang="en"):
    if item_id in ITEMS:
        return ITEMS[item_id][lang] if lang in ("en", "uk") else ITEMS[item_id]["en"]
    return conf["custom"].get(item_id, item_id)


def active(conf):
    """True when the host asked for anything this time."""
    return any(q > 0 for q in conf["items"].values())


# ---------------- claims ----------------

def claims(sid):
    """{(itemId, n): sub} for every claimed slot."""
    out = {}
    for it in store._query_all(KeyConditionExpression=Key("PK").eq(f"BRING#{sid}")):
        item, _, n = it["SK"].rpartition("#")
        out[(item, int(n))] = it["sub"]
    return out


def my_pick(sub, sid):
    return store.table().get_item(Key={"PK": f"MEMBER#{sub}", "SK": f"BRING#{sid}"}).get("Item")


def left(conf, taken):
    """{itemId: free slots} for the items asked for."""
    used = {}
    for (item, n), _ in taken.items():
        if n <= conf["items"].get(item, 0):
            used[item] = used.get(item, 0) + 1
    return {i: q - used.get(i, 0) for i, q in conf["items"].items() if q > 0}


def claim(sub, sid, item_id, conf):
    """Takes the first free slot of item_id. Returns None on success or an error code."""
    qty = conf["items"].get(item_id, 0)
    if qty <= 0:
        return "not_needed"
    if my_pick(sub, sid):
        return "already_picked"
    client = store._resource().meta.client  # the resource's client: plain Python values (boto3 serialises them)
    table = store.table().name
    t = store.now_iso()
    for n in range(1, qty + 1):
        try:
            client.transact_write_items(TransactItems=[
                {"Put": {"TableName": table, "Item": {"PK": f"BRING#{sid}", "SK": f"{item_id}#{n}", "sub": sub, "at": t},
                         "ConditionExpression": "attribute_not_exists(PK)"}},
                {"Put": {"TableName": table, "Item": {"PK": f"MEMBER#{sub}", "SK": f"BRING#{sid}", "item": item_id, "slot": n, "at": t},
                         "ConditionExpression": "attribute_not_exists(PK)"}}])
            return None
        except client.exceptions.TransactionCanceledException as e:
            reasons = [r.get("Code") for r in (e.response.get("CancellationReasons") or [])]
            if len(reasons) > 1 and reasons[1] == "ConditionalCheckFailed":
                return "already_picked"
            continue  # that slot was taken a moment ago: try the next one
    return "taken"


def release(sub, sid):
    """Frees the member's pick (they changed their mind, cancelled, or Chad removed them). Safe if there is none."""
    mine = my_pick(sub, sid)
    if not mine:
        return False
    key = {"PK": f"BRING#{sid}", "SK": f"{mine['item']}#{int(mine['slot'])}"}
    slot = store.table().get_item(Key=key).get("Item")
    if slot and slot.get("sub") == sub:
        store.table().delete_item(Key=key)
    store.table().delete_item(Key={"PK": f"MEMBER#{sub}", "SK": f"BRING#{sid}"})
    return True
