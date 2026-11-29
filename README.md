# 🛡️ HealthGuard

**Scan it. Check it. Eat it before it goes off.**
A personalised food-safety and expiry-tracking app that helps households waste less food without putting their health at risk.

- **Live app:** https://healthguard-kwxc5ar2vesx6bpnqcxsv7.streamlit.app/
- **Team:** HealthGuard Team
- **Members:** Adebayo Micheal Temidire (Team Leader), Jesse Obeng Andoh Appiah, Aisha Yussuf
- **Hackathon track:** Health · **SDG:** 12 (Responsible Consumption and Production), target 12.3

---

## 1. Problem

Households are the biggest source of food waste. UNEP's *Food Waste Index Report 2024* estimates that the world wasted **1.05 billion tonnes of food in 2022**, about **19%** of the food available to consumers, and that **households accounted for 60%** of it (about 79 kg per person per year). Food loss and waste generates **8-10% of global greenhouse gas emissions**.

People also throw food away for a reason that is rarely discussed: **they are not sure it is safe or suitable for them.** Someone with a food allergy, diabetes, hypertension or a medication restriction cannot simply "eat whatever is about to expire", and labels are long, in small print, and often in another language. The result is either risky eating or avoidable waste.

## 2. Solution

HealthGuard combines two things in one simple web app:

1. **A personal safety check.** Enter a barcode and your health profile (allergies, conditions, medications). HealthGuard looks the product up in Open Food Facts and returns a clear verdict.
2. **A waste-prevention pantry.** Add products with their expiry dates. HealthGuard tells you what to **eat first** (only items that are in date *and* safe for you), gives storage tips, and tracks the food, money and CO₂e you saved.

### Features

| Feature | What it does |
|---|---|
| Barcode lookup | Open Food Facts product data, with input validation |
| Allergy check | Declared allergens, "may contain" traces and ingredient keywords (14 allergens incl. the EU list) |
| Condition check | Sugar, salt, saturated fat and energy limits for diabetes, hypertension, high cholesterol, weight control |
| Medication reminders | Short, conservative food-drug warnings (e.g. grapefruit and statins). Not a clinical checker |
| **Multi-state verdict** | 🚨 Not safe · ⚠️ Couldn't verify (missing data) · ✅ No conflicts · ℹ️ Nothing checked (empty profile) |
| Safer alternatives | Searches the same category and keeps products that pass your profile, best Nutri-Score first |
| Pantry and expiry tracker | Colour-coded days left, "Ate it" / "Wasted" buttons, JSON export and import |
| "Eat this first" | Soonest-expiring items that are in date and safe for your profile |
| Storage tips | Category-based tips to extend shelf life |
| Impact dashboard | Food saved, money saved, CO₂e avoided, plus what is at risk in the next 3 days |

**Design principle:** a safety app must never give false reassurance. Missing data is shown as missing (never treated as zero), and "no data" never turns into a green tick.

## 3. Data and methodology

- **Source:** [Open Food Facts](https://world.openfoodfacts.org) (open, crowd-sourced, ODbL licence), accessed through its public API v2.
- **Analysis notebook:** [`notebooks/healthguard_analysis.ipynb`](notebooks/healthguard_analysis.ipynb) collects a sample of products, cleans it (de-duplication, numeric coercion, removal of impossible values), measures data completeness, shows how often each condition flag fires, and models an impact scenario. It reuses the exact rules from `app/logic.py`.
- **Rules engine:** `app/logic.py` (pure Python, covered by 18 unit tests in `tests/test_logic.py`). Allergen matching uses word-boundary matching and a false-positive list (e.g. *cocoa butter* is not dairy, *eggplant* is not egg).
- **Thresholds:** simplified rules of thumb (sugar > 10 g, salt > 1.5 g, saturated fat > 5 g, energy > 400 kcal per 100 g). They are intentionally conservative and are not clinical guidance.

## 4. Impact measurement

All figures are computed from what the user tracks in the pantry.

| Metric | Formula |
|---|---|
| Food saved (kg) | Sum of weights of items marked *Ate it* |
| Money saved | Sum of prices entered for those items |
| CO₂e avoided (kg) | Food saved (kg) × emission factor |
| At risk now | Items not yet expired that expire within 3 days |

**Assumptions (editable in the app sidebar):**
- Emission factor default is **2.5 kg CO₂e per kg of food wasted**. This is an assumed, editable estimate (change it in the app sidebar), so impact figures should be read as estimates.
- Weights and prices are entered by the user.

**Scale scenario (notebook, section 7):** if 10,000 users cut household waste by 20% from UNEP's 79 kg/person/year baseline, that is about 158 tonnes of food per year. These are scenarios, not forecasts, and depend on users changing behaviour.

**Scalability:** the app is stateless and runs on free hosting; the data source is global and multilingual; the rules engine is separate from the UI, so the same logic can power a mobile app or an API. Next steps are persistent accounts, local-language ingredient matching, and retailer or food-bank integrations.

## 5. Run it locally

```bash
git clone https://github.com/AishaYussuf/healthguard.git
cd healthguard
pip install -r requirements.txt
streamlit run app/app.py
```

Deploy on [Streamlit Community Cloud](https://streamlit.io/cloud): set **Main file path** to `app/app.py`.

To run the analysis: `pip install pandas matplotlib requests jupyter`, then open `notebooks/healthguard_analysis.ipynb`.

To run the tests: `python -m unittest discover tests -v`

## 6. Repository structure

```
app/app.py                  Streamlit interface (3 tabs: check, pantry, impact)
app/logic.py                Rules engine and impact maths
notebooks/                  Open Food Facts data analysis
data/raw_off.json           Raw Open Food Facts sample (created by the notebook)
tests/test_logic.py         Unit tests for the rules engine
requirements.txt
```

## 7. Limitations (please read)

- **HealthGuard is not medical advice.** Always read the physical label and ask a health professional.
- Open Food Facts is crowd-sourced and can be incomplete or wrong; ingredient text is in the product's original language, so keyword matching can miss or over-warn.
- Pantry data lives in the browser session. Use **Export** to keep it (Streamlit Community Cloud does not store user data).
- Camera barcode scanning is not included yet; barcodes are typed in.
- Medication warnings cover a small, well-known set and are reminders only.

## 8. Team

| Name | Role |
|---|---|
| Adebayo Micheal Temidire | Team Leader |
| Jesse Obeng Andoh Appiah | Team Member |
| Aisha Yussuf | Team Member |

## 9. Acknowledgements

Product data © Open Food Facts contributors (ODbL). Food waste statistics: UNEP, *Food Waste Index Report 2024*.
