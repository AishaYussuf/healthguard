"""HealthGuard - personalised food safety + expiry tracking to cut household food waste (SDG 12)."""
import json
from datetime import date, timedelta

import pandas as pd
import requests
import streamlit as st

from logic import (ALLERGENS, CONDITIONS, MEDICATIONS, assess, check_medications, clean_barcode,
                   days_left, eat_first, expiry_label, has_data, impact, num, rank_alternatives,
                   slim, storage_tip)

st.set_page_config(page_title="HealthGuard", page_icon="🛡️", layout="centered")

API = "https://world.openfoodfacts.org"
HEADERS = {"User-Agent": "HealthGuard-Hackathon/0.2"}
FIELDS = ("code,product_name,brands,allergens_tags,traces_tags,nutriments,nutriscore_grade,"
          "ingredients_text,ingredients_text_en,image_front_small_url,categories_tags,"
          "product_quantity")

# Samples are real Open Food Facts barcodes; labels match the product that loads.
SAMPLES = {"Nutella": "3017620422003", "Coca-Cola": "5449000000996", "Prince (LU biscuits)": "7622210449283"}


# ---------------------------------------------------------------- data access
@st.cache_data(show_spinner=False, ttl=3600)
def fetch_product(barcode: str):
    """Raises on network errors, so failures are NOT cached."""
    r = requests.get(f"{API}/api/v2/product/{barcode}.json", params={"fields": FIELDS},
                     headers=HEADERS, timeout=10)
    r.raise_for_status()
    data = r.json()
    return data.get("product") if data.get("status") == 1 else None


@st.cache_data(show_spinner=False, ttl=3600)
def fetch_alternatives(category_tag: str):
    r = requests.get(f"{API}/api/v2/search", params={
        "categories_tags": category_tag, "fields": FIELDS, "page_size": 40,
        "sort_by": "popularity_key"}, headers=HEADERS, timeout=10)
    r.raise_for_status()
    return r.json().get("products", [])


# ---------------------------------------------------------------- pantry state
def _init_state():
    st.session_state.setdefault("pantry", [])
    st.session_state.setdefault("next_id", 1)


def add_item(product, expiry, grams, price):
    st.session_state.pantry.append({
        "id": st.session_state.next_id, "name": product.get("product_name") or "Unknown product",
        "expiry": expiry.isoformat(), "grams": float(grams), "price": float(price),
        "status": "active", "product": slim(product)})
    st.session_state.next_id += 1


def set_status(item_id, status):
    for i in st.session_state.pantry:
        if i["id"] == item_id:
            i["status"] = status


def remove_item(item_id):
    st.session_state.pantry = [i for i in st.session_state.pantry if i["id"] != item_id]


def load_demo():
    today = date.today()
    demo = [
        ("Greek yogurt", 2, 500, 2.5, "milk, live cultures", ["en:dairies", "en:yogurts"], 4.0),
        ("Wholemeal bread", 1, 400, 1.8, "wheat flour, water, yeast, salt", ["en:breads"], 3.0),
        ("Fresh spinach", 3, 200, 2.0, "spinach", ["en:vegetables"], 0.5),
        ("Cheddar cheese", 9, 200, 3.5, "milk, salt, cheese cultures", ["en:cheeses"], 0.1),
        ("Orange juice", 5, 1000, 2.2, "orange juice", ["en:juices"], 8.5),
        ("Chicken breast", -1, 500, 5.0, "chicken", ["en:meats"], 0.0),
    ]
    for name, days, grams, price, ingredients, cats, sugar in demo:
        add_item({"product_name": name, "ingredients_text": ingredients, "categories_tags": cats,
                  "nutriments": {"sugars_100g": sugar, "salt_100g": 0.3}},
                 today + timedelta(days=days), grams, price)


_init_state()

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("👤 Health profile")
    my_allergens = st.multiselect("Allergies", list(ALLERGENS))
    my_conditions = st.multiselect("Conditions", list(CONDITIONS))
    my_meds = st.multiselect("Medications (optional)", list(MEDICATIONS))
    with st.expander("⚙️ Impact assumptions"):
        co2_factor = st.number_input("kg CO₂e per kg of food wasted", 0.1, 10.0, 2.5, 0.1,
                                     help="Editable estimate. See README for the source.")
        currency = st.text_input("Currency symbol", "$")
    st.caption("⚠️ HealthGuard is not medical advice. Always read the label "
               "and consult a health professional.")

profile = (my_allergens, my_conditions, my_meds)


# ---------------------------------------------------------------- shared UI
def show_verdict(level, allergy_hits, condition_hits, missing):
    if level == "unsafe":
        st.error("🚨 **NOT SAFE for you**")
    elif level == "no_profile":
        st.info("ℹ️ Nothing was checked yet. Add allergies, conditions or medications in the "
                "sidebar for a personalised result.")
    elif level == "unknown":
        st.warning("⚠️ **Couldn't verify.** This product has no allergen or ingredient data. "
                   "Read the physical label.")
    elif level == "caution":
        st.warning("⚠️ **Caution** for your health conditions")
    else:
        st.success("✅ No conflicts found with your profile")
    for name, kind in allergy_hits:
        st.write(f"- **{name}**: {kind}")
    for cond, msg in condition_hits:
        st.write(f"- {cond}: {msg}")
    if missing:
        st.caption("Nutrition data is missing for: " + ", ".join(sorted(set(missing))) +
                   ". Those conditions could not be checked.")


def fmt(n, key, digits, unit):
    v = num(n, key)
    return "n/a" if v is None else f"{v:.{digits}f} {unit}"


# ---------------------------------------------------------------- tab 1: check
def render_check():
    st.write("Scan a food product to see if it's safe for *you*.")
    c1, c2 = st.columns([3, 2])
    raw = c1.text_input("Barcode number", placeholder="e.g. 3017620422003")
    sample = c2.selectbox("Or try a sample", ["-"] + list(SAMPLES))
    if raw.strip():
        barcode = clean_barcode(raw)
        if not barcode:
            st.error("A barcode has 8, 12, 13 or 14 digits. Please check the number.")
            return
    elif sample != "-":
        barcode = SAMPLES[sample]
    else:
        return

    try:
        with st.spinner("Looking up product..."):
            product = fetch_product(barcode)
    except requests.RequestException:
        st.error("Could not reach Open Food Facts. Check your connection and retry.")
        return
    if product is None:
        st.warning("Product not found in the database.")
        return

    st.subheader(f"{product.get('product_name') or 'Unknown product'} · {product.get('brands') or ''}")
    if product.get("image_front_small_url"):
        st.image(product["image_front_small_url"], width=140)

    level, a_hits, c_hits, missing = assess(product, *profile)
    show_verdict(level, a_hits, c_hits, missing)
    for med, msg in check_medications(product, my_meds):
        st.warning(f"💊 **{med}**: {msg} Ask your pharmacist or doctor.")

    n = product.get("nutriments") or {}
    st.markdown("#### Nutrition per 100g")
    cols = st.columns(4)
    cols[0].metric("Energy", fmt(n, "energy-kcal_100g", 0, "kcal"))
    cols[1].metric("Sugars", fmt(n, "sugars_100g", 1, "g"))
    cols[2].metric("Sat. fat", fmt(n, "saturated-fat_100g", 1, "g"))
    cols[3].metric("Salt", fmt(n, "salt_100g", 2, "g"))
    st.write(f"**Nutri-Score:** {(product.get('nutriscore_grade') or 'n/a').upper()}")
    with st.expander("Ingredients"):
        st.write(product.get("ingredients_text_en") or product.get("ingredients_text") or "Not available.")
    st.caption(f"💡 Storage tip: {storage_tip(product)}")
    st.caption("Data from Open Food Facts. It is community-maintained and may be incomplete.")

    # Safer alternatives
    cats = product.get("categories_tags") or []
    if level in ("unsafe", "caution", "unknown") and cats:
        if st.button("🔄 Find safer alternatives"):
            try:
                found = rank_alternatives(fetch_alternatives(cats[-1]), *profile,
                                          exclude_code=product.get("code"))
            except requests.RequestException:
                found = None
                st.error("Could not search for alternatives right now.")
            if found is not None:
                if not found:
                    st.info("No better match found in this category. Try another product.")
                for p in found:
                    grade = (p.get("nutriscore_grade") or "n/a").upper()
                    st.write(f"- [{p['product_name']}]({API}/product/{p.get('code')}) · "
                             f"{p.get('brands') or ''} · Nutri-Score {grade}")
                if found:
                    st.caption("Only products with ingredient data that pass your profile are shown. "
                               "Always confirm on the label.")

    # Add to pantry
    st.markdown("#### Add to my pantry")
    try:
        default_g = float(product.get("product_quantity") or 250)
    except (TypeError, ValueError):
        default_g = 250.0
    with st.form(f"add_{barcode}"):
        expiry = st.date_input("Expiry / best-before date", date.today() + timedelta(days=7))
        grams = st.number_input("Weight (g)", 1.0, 20000.0, max(default_g, 1.0), 50.0)
        price = st.number_input(f"Price ({currency})", 0.0, 10000.0, 0.0, 0.5)
        if st.form_submit_button("➕ Add to pantry"):
            add_item(product, expiry, grams, price)
            st.success("Added! See the My pantry tab.")


# ---------------------------------------------------------------- tab 2: pantry
def render_pantry():
    pantry = st.session_state.pantry
    if not pantry:
        st.info("Your pantry is empty. Check a product and add it, or load demo data.")
        if st.button("Load demo pantry"):
            load_demo()
            st.rerun()
    else:
        picks = eat_first(pantry, *profile)
        if picks:
            st.success("🍽️ **Eat this first:** " + " → ".join(
                f"{p['name']} ({days_left(p)}d)" for p in picks))
        elif any(i["status"] == "active" for i in pantry):
            st.info("Nothing in your pantry is both safe for your profile and in date.")

        active = sorted((i for i in pantry if i["status"] == "active"), key=days_left)
        for i in active:
            d = days_left(i)
            level, a_hits, _, _ = assess(i["product"], *profile)
            with st.container(border=True):
                c1, c2, c3, c4 = st.columns([4, 1.2, 1.2, 1])
                c1.markdown(f"**{i['name']}**  \n{expiry_label(d)} · {i['grams']:.0f} g")
                c2.button("Ate it", key=f"eat_{i['id']}", on_click=set_status, args=(i["id"], "eaten"))
                c3.button("Wasted", key=f"waste_{i['id']}", on_click=set_status, args=(i["id"], "wasted"))
                c4.button("🗑️", key=f"del_{i['id']}", on_click=remove_item, args=(i["id"],))
                if d < 0:
                    st.caption("Past its date. When in doubt, throw it out.")
                if level == "unsafe":
                    st.caption("🚨 Not safe for your profile: " + ", ".join(n for n, _ in a_hits))
                elif level == "unknown":
                    st.caption("⚠️ No ingredient data. Check the label.")
                st.caption(f"💡 {storage_tip(i['product'])}")

        st.download_button("⬇️ Export pantry (JSON)", json.dumps(pantry, indent=1),
                           "healthguard_pantry.json", "application/json")
    up = st.file_uploader("Import a saved pantry", type="json")
    if up is not None and st.button("Import"):
        try:
            data = json.load(up)
            assert isinstance(data, list)
            st.session_state.pantry = data
            st.session_state.next_id = max([i["id"] for i in data] + [0]) + 1
            st.rerun()
        except (ValueError, AssertionError, KeyError, TypeError):
            st.error("That file is not a valid HealthGuard pantry.")


# ---------------------------------------------------------------- tab 3: impact
def render_impact():
    saved, wasted, risk = impact(st.session_state.pantry, co2_factor)
    st.subheader("🌍 Your impact")
    c = st.columns(3)
    c[0].metric("Food eaten, not binned", f"{saved['kg']:.2f} kg")
    c[1].metric("Money saved", f"{currency}{saved['money']:.2f}")
    c[2].metric("CO₂e avoided", f"{saved['co2']:.2f} kg")
    if risk["items"]:
        st.warning(f"⏰ {risk['items']} item(s) expire within 3 days: {risk['kg']:.2f} kg, "
                   f"{currency}{risk['money']:.2f} and {risk['co2']:.2f} kg CO₂e are at stake.")
    if saved["items"] or wasted["items"]:
        st.bar_chart(pd.DataFrame({"kg": [saved["kg"], wasted["kg"]]},
                                  index=["Eaten in time", "Wasted"]))
    else:
        st.info("Mark pantry items as eaten or wasted to see your impact.")
    with st.expander("How is this calculated?"):
        st.markdown(
            f"- **Food saved** = weight of items you marked *Ate it* (you enter the weight).\n"
            f"- **Money saved** = the price you entered for those items.\n"
            f"- **CO₂e avoided** = food saved (kg) × **{co2_factor} kg CO₂e/kg** (editable in the sidebar).\n"
            f"- These are estimates based on your own tracking, not a controlled comparison.")


# ---------------------------------------------------------------- main
st.title("🛡️ HealthGuard")
tab_check, tab_pantry, tab_impact = st.tabs(["🔍 Check a product", "🥫 My pantry", "🌍 Impact"])
with tab_check:
    render_check()
with tab_pantry:
    render_pantry()
with tab_impact:
    render_impact()
