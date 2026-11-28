"""HealthGuard - Step 1: barcode lookup + nutrition + allergy/health check."""
import requests
import streamlit as st

st.set_page_config(page_title="HealthGuard", page_icon="🛡️", layout="centered")

OFF_URL = "https://world.openfoodfacts.org/api/v2/product/{}.json"
FIELDS = ("product_name,brands,allergens_tags,traces_tags,nutriments,"
          "nutriscore_grade,ingredients_text,image_front_small_url")

# Allergen label -> (Open Food Facts tag, keywords for ingredient-text fallback)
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
}

# Health condition -> list of (nutrient key, limit per 100g, message)
CONDITIONS = {
    "Diabetes": [("sugars_100g", 10, "High sugar (>10 g/100g)")],
    "Hypertension": [("salt_100g", 1.5, "High salt (>1.5 g/100g)")],
    "High cholesterol": [("saturated-fat_100g", 5, "High saturated fat (>5 g/100g)")],
    "Obesity / weight control": [("energy-kcal_100g", 400, "Energy dense (>400 kcal/100g)")],
}

SAMPLES = {"Nutella": "3017620422003", "Coca-Cola": "5449000000996", "Oreo": "7622210449283"}


@st.cache_data(show_spinner=False, ttl=3600)
def fetch_product(barcode: str):
    try:
        r = requests.get(
            OFF_URL.format(barcode), params={"fields": FIELDS},
            headers={"User-Agent": "HealthGuard-Hackathon/0.1"}, timeout=10,
        )
        r.raise_for_status()
        data = r.json()
        return data.get("product") if data.get("status") == 1 else None
    except requests.RequestException:
        return "error"


def check_allergens(product, user_allergens):
    """Conservative: flag declared allergens, 'may contain' traces, and ingredient keywords."""
    declared = set(product.get("allergens_tags", []))
    traces = set(product.get("traces_tags", []))
    text = (product.get("ingredients_text") or "").lower()
    found = []
    for name in user_allergens:
        tag, keywords = ALLERGENS[name]
        if tag in declared:
            found.append((name, "CONTAINS"))
        elif tag in traces:
            found.append((name, "MAY CONTAIN traces"))
        elif any(k in text for k in keywords):
            found.append((name, "POSSIBLE (found in ingredient text)"))
    return found


def check_conditions(product, conditions):
    n = product.get("nutriments", {})
    return [(c, msg) for c in conditions
            for key, limit, msg in CONDITIONS[c] if (n.get(key) or 0) > limit]


# ---------- Sidebar: health profile ----------
with st.sidebar:
    st.header("👤 Health profile")
    my_allergens = st.multiselect("Allergies", list(ALLERGENS))
    my_conditions = st.multiselect("Conditions", list(CONDITIONS))
    st.caption("⚠️ HealthGuard is not medical advice. Always read the label "
               "and consult a health professional.")

# ---------- Main ----------
st.title("🛡️ HealthGuard")
st.write("Scan a food product to see if it's safe for *you*.")

col1, col2 = st.columns([3, 2])
barcode = col1.text_input("Barcode number", placeholder="e.g. 3017620422003").strip()
sample = col2.selectbox("Or try a sample", ["-"] + list(SAMPLES))
if sample != "-":
    barcode = SAMPLES[sample]

if barcode:
    with st.spinner("Looking up product..."):
        product = fetch_product(barcode)

    if product == "error":
        st.error("Could not reach Open Food Facts. Check your connection and retry.")
    elif product is None:
        st.warning("Product not found in the database.")
    else:
        st.subheader(f"{product.get('product_name', 'Unknown')} "
                     f"· {product.get('brands', '')}")
        if product.get("image_front_small_url"):
            st.image(product["image_front_small_url"], width=140)

        # Safety verdict
        allergy_hits = check_allergens(product, my_allergens)
        condition_hits = check_conditions(product, my_conditions)
        if allergy_hits:
            st.error("🚨 **NOT SAFE for you**")
            for name, level in allergy_hits:
                st.write(f"- **{name}**: {level}")
        elif condition_hits:
            st.warning("⚠️ **Caution** for your health conditions")
        else:
            st.success("✅ No conflicts found with your profile")
        for cond, msg in condition_hits:
            st.write(f"- {cond}: {msg}")

        # Nutrition
        n = product.get("nutriments", {})
        st.markdown("#### Nutrition per 100g")
        c = st.columns(4)
        c[0].metric("Energy", f"{n.get('energy-kcal_100g', 0):.0f} kcal")
        c[1].metric("Sugars", f"{n.get('sugars_100g', 0):.1f} g")
        c[2].metric("Sat. fat", f"{n.get('saturated-fat_100g', 0):.1f} g")
        c[3].metric("Salt", f"{n.get('salt_100g', 0):.2f} g")
        grade = (product.get("nutriscore_grade") or "n/a").upper()
        st.write(f"**Nutri-Score:** {grade}")
        with st.expander("Ingredients"):
            st.write(product.get("ingredients_text") or "Not available.")
