# HealthGuard

> Scan a food product to see whether it is suitable for your allergies and health conditions.

**Track:** Health | **SDG 12:** Responsible Consumption and Production

## Problem
Households often discard food before they fully understand when or why it should be consumed, contributing to avoidable food waste. At the same time, people with allergies or conditions such as diabetes or hypertension need to assess product ingredients and nutrition quickly. Labels can be difficult to interpret during everyday shopping, and allergen information may be unclear or inconsistent. HealthGuard helps users turn barcode and nutrition data into an immediate, profile-based warning.

## Solution
HealthGuard is a Streamlit app that:

- Looks up packaged foods with their barcode through the Open Food Facts API.
- Checks declared allergens, may-contain traces, and likely allergen ingredients.
- Flags nutrition thresholds for diabetes, hypertension, high cholesterol, and weight control.
- Displays energy, sugar, saturated fat, salt, Nutri-Score, ingredients, and product images.
- Provides ready-made sample barcodes for quick testing.

## Run locally
Requires Python 3.9 or later.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app/app.py
```

Open the local URL shown by Streamlit, usually `http://localhost:8501`.

## Data
Product data is retrieved from [Open Food Facts](https://world.openfoodfacts.org) under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/). An internet connection is required.

## Impact metrics
For a future household impact dashboard:

- **Food saved:** sum of estimated meal or package quantities consumed instead of discarded.
- **Money saved:** food saved quantity multiplied by the average purchase price per unit.
- **CO2 avoided:** food saved quantity in kilograms multiplied by an evidence-based product-category emission factor.

HealthGuard's current prototype does not collect expiry records or calculate these impact totals.

## Team
- Jesse Obeng Andoh Appiah
- Adebayo Micheal Temidire (Team Leader)
- Aisha Yussuf

## Disclaimer
HealthGuard is not medical advice. Safety checks are guidance based on available product data and may be incomplete. Always read the product label and consult a qualified health professional.

Copyright 2026 HealthGuard Team
