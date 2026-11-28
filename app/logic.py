"""HealthGuard core logic: allergen / condition / medication checks and pantry maths.

No Streamlit imports here, so everything can be unit-tested and reused in the notebook.
"""
import re
from datetime import date

# Allergen label -> (Open Food Facts tag, ingredient-text keywords)
ALLERGENS = {
    "Milk": ("en:milk", ["milk", "lactose", "whey", "casein", "butter", "cream"]),
    "Gluten": ("en:gluten", ["gluten", "wheat", "barley", "rye"]),
    "Peanuts": ("en:peanuts", ["peanut", "groundnut"]),
    "Tree nuts": ("en:nuts", ["almond", "hazelnut", "walnut", "cashew", "pistachio"]),
    "Eggs": ("en:eggs", ["egg", "albumen"]),
    "Soy": ("en:soybeans", ["soy", "soya"]),
    "Fish": ("en:fish", ["fish", "anchovy", "cod", "salmon"]),
    "Shellfish": ("en:crustaceans", ["shrimp", "prawn", "crab", "lobster"]),
    "Sesame": ("en:sesame-seeds", ["sesame", "tahini"]),
    "Celery": ("en:celery", ["celery", "celeriac"]),
    "Mustard": ("en:mustard", ["mustard"]),
    "Lupin": ("en:lupin", ["lupin"]),
    "Molluscs": ("en:molluscs", ["mollusc", "squid", "oyster", "mussel", "clam"]),
    "Sulphites": ("en:sulphur-dioxide-and-sulphites", ["sulphite", "sulfite", "sulphur dioxide"]),
}

# Phrases that contain an allergen keyword but are NOT that allergen
FALSE_POSITIVES = {
    "Milk": ["cocoa butter", "shea butter", "coconut milk", "almond milk", "soy milk",
             "soya milk", "oat milk", "rice milk", "cream of tartar", "peanut butter",
             "nut butter", "coconut cream"],
    "Eggs": ["eggplant"],
}

# Condition -> list of (nutrient key, limit per 100g, message)
CONDITIONS = {
    "Diabetes": [("sugars_100g", 10, "High sugar (>10 g/100g)")],
    "Hypertension": [("salt_100g", 1.5, "High salt (>1.5 g/100g)")],
    "High cholesterol": [("saturated-fat_100g", 5, "High saturated fat (>5 g/100g)")],
    "Obesity / weight control": [("energy-kcal_100g", 400, "Energy dense (>400 kcal/100g)")],
}

# Medication -> (keywords found in name/ingredients/categories, warning). Deliberately small
# and conservative: a reminder to ask a pharmacist, not a clinical interaction checker.
MEDICATIONS = {
    "Warfarin": (["spinach", "kale", "broccoli", "cabbage", "parsley", "cranberry", "green tea"],
                 "Vitamin K-rich foods can change how warfarin works. Keep intake steady."),
    "Statins": (["grapefruit", "pomelo"],
                "Grapefruit can raise statin levels in the blood."),
    "MAOI antidepressants": (["cheese", "soy sauce", "miso", "sauerkraut", "salami", "yeast extract",
                              "fermented", "cured"],
                             "Tyramine-rich foods can raise blood pressure with MAOIs."),
    "ACE inhibitors / potassium-sparing diuretics": (
        ["potassium chloride", "banana", "coconut water", "dried apricot"],
        "High-potassium foods or salt substitutes can push potassium too high."),
    "Levothyroxine": (["soy", "soya", "bran", "calcium"],
                      "Soy, fibre and calcium can reduce absorption. Take the medicine apart from them."),
    "Tetracycline / quinolone antibiotics": (["milk", "yogurt", "yoghurt", "cheese", "calcium"],
                                             "Dairy and calcium can reduce absorption. Separate by a few hours."),
}

# Storage tips by keyword (matched on name + category tags). Conservative, label always wins.
STORAGE_TIPS = [
    (["yogurt", "yoghurt", "milk", "dairies", "cheese", "cream"],
     "Keep refrigerated (4 °C or below). Once opened, use within a few days and keep sealed."),
    (["bread", "bakery", "biscuit", "cake"],
     "Keep in a cool, dry place. Slice and freeze what you will not eat in 2 days."),
    (["fruit", "vegetable", "spinach", "salad", "lettuce"],
     "Store leafy greens unwashed in the fridge with a paper towel. Freeze ripe fruit for later."),
    (["meat", "chicken", "poultry", "fish", "seafood"],
     "Keep raw meat/fish on the bottom shelf of the fridge or freeze on the day of purchase."),
    (["juice", "beverage", "drink"],
     "Refrigerate after opening and finish within the time on the label."),
]
DEFAULT_TIP = "Store as directed on the label. Keep opened packs sealed, in the fridge if perishable."

NUT_KEYS = ("energy-kcal_100g", "sugars_100g", "saturated-fat_100g", "salt_100g")
KEEP_KEYS = ("code", "product_name", "brands", "allergens_tags", "traces_tags", "ingredients_text",
             "ingredients_text_en", "categories_tags", "nutriscore_grade")


def clean_barcode(raw):
    """Return digits only if the length looks like EAN-8 / UPC-A / EAN-13 / GTIN-14, else None."""
    digits = re.sub(r"\D", "", raw or "")
    return digits if len(digits) in (8, 12, 13, 14) else None


def num(nutriments, key):
    """Return a float or None (missing / non-numeric)."""
    try:
        return float(nutriments[key])
    except (KeyError, TypeError, ValueError):
        return None


def ingredient_text(product):
    return (product.get("ingredients_text_en") or product.get("ingredients_text") or "").lower()


def has_data(product):
    """True if there is enough information to judge allergens."""
    return bool(ingredient_text(product) or product.get("allergens_tags"))


def _contains(text, keyword):
    return re.search(r"\b" + re.escape(keyword), text) is not None


def check_allergens(product, user_allergens):
    """Conservative: flag declared allergens, 'may contain' traces and ingredient keywords."""
    declared = set(product.get("allergens_tags") or [])
    traces = set(product.get("traces_tags") or [])
    raw_text = ingredient_text(product)
    found = []
    for name in user_allergens:
        tag, keywords = ALLERGENS[name]
        text = raw_text
        for phrase in FALSE_POSITIVES.get(name, []):
            text = text.replace(phrase, " ")
        if tag in declared:
            found.append((name, "CONTAINS"))
        elif tag in traces:
            found.append((name, "MAY CONTAIN traces"))
        elif any(_contains(text, k) for k in keywords):
            found.append((name, "POSSIBLE (found in ingredient text)"))
    return found


def check_conditions(product, conditions):
    """Return (hits, missing). Missing nutrients are reported, never treated as zero."""
    n = product.get("nutriments") or {}
    hits, missing = [], []
    for c in conditions:
        for key, limit, msg in CONDITIONS[c]:
            value = num(n, key)
            if value is None:
                missing.append(c)
            elif value > limit:
                hits.append((c, msg))
    return hits, missing


def check_medications(product, meds):
    text = " ".join([ingredient_text(product), (product.get("product_name") or "").lower(),
                     " ".join(product.get("categories_tags") or [])])
    return [(m, MEDICATIONS[m][1]) for m in meds
            if any(_contains(text, k) for k in MEDICATIONS[m][0])]


def assess(product, allergens, conditions, meds=()):
    """Return (level, allergy_hits, condition_hits, missing_nutrients).

    level: unsafe | unknown | no_profile | caution | ok
    """
    a = check_allergens(product, allergens)
    c, missing = check_conditions(product, conditions)
    if a:
        level = "unsafe"
    elif not (allergens or conditions or meds):
        level = "no_profile"
    elif allergens and not has_data(product):
        level = "unknown"
    elif c:
        level = "caution"
    else:
        level = "ok"
    return level, a, c, missing


def storage_tip(product):
    blob = ((product.get("product_name") or "").lower() + " " +
            " ".join(product.get("categories_tags") or []))
    for keywords, tip in STORAGE_TIPS:
        if any(k in blob for k in keywords):
            return tip
    return DEFAULT_TIP


def slim(product):
    """Keep only the fields needed later, so the pantry stays small."""
    out = {k: product.get(k) for k in KEEP_KEYS if k in product}
    out["nutriments"] = {k: v for k, v in (product.get("nutriments") or {}).items() if k in NUT_KEYS}
    return out


def days_left(item, today=None):
    today = today or date.today()
    return (date.fromisoformat(item["expiry"]) - today).days


def expiry_label(d):
    if d < 0:
        return f"🔴 Expired {-d} day(s) ago"
    if d == 0:
        return "🔴 Expires today"
    if d <= 2:
        return f"🟠 {d} day(s) left"
    if d <= 5:
        return f"🟡 {d} days left"
    return f"🟢 {d} days left"


def impact(pantry, co2_per_kg, at_risk_days=3, today=None):
    """Transparent impact estimates from tracked items.

    saved  = items marked eaten (kg, money, CO2e not wasted)
    wasted = items marked wasted
    at_risk = active, not yet expired, expiring within `at_risk_days`
    """
    def total(items):
        kg = sum(i["grams"] for i in items) / 1000
        return {"items": len(items), "kg": kg, "money": sum(i["price"] for i in items),
                "co2": kg * co2_per_kg}

    saved = [i for i in pantry if i["status"] == "eaten"]
    wasted = [i for i in pantry if i["status"] == "wasted"]
    risk = [i for i in pantry if i["status"] == "active"
            and 0 <= days_left(i, today) <= at_risk_days]
    return total(saved), total(wasted), total(risk)


def eat_first(pantry, allergens, conditions, meds=(), limit=3, today=None):
    """Active, unexpired items that are safe for this profile, soonest expiry first."""
    ranked = []
    for i in pantry:
        if i["status"] != "active" or days_left(i, today) < 0:
            continue
        level = assess(i["product"], allergens, conditions, meds)[0]
        if level in ("ok", "no_profile", "caution"):
            ranked.append(i)
    return sorted(ranked, key=lambda i: days_left(i, today))[:limit]


NUTRI_ORDER = {"a": 0, "b": 1, "c": 2, "d": 3, "e": 4}


def rank_alternatives(candidates, allergens, conditions, meds=(), exclude_code=None, limit=5):
    """Keep candidates that pass this profile with real data, best Nutri-Score first."""
    good = []
    for p in candidates:
        if not p.get("product_name") or p.get("code") == exclude_code or not has_data(p):
            continue
        if assess(p, allergens, conditions, meds)[0] in ("ok", "no_profile"):
            good.append(p)
    return sorted(good, key=lambda p: NUTRI_ORDER.get((p.get("nutriscore_grade") or "").lower(), 9))[:limit]
