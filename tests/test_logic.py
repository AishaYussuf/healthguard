"""Unit tests for HealthGuard core logic (app/logic.py)."""
from datetime import date, timedelta
import pytest

from logic import (
    assess,
    check_allergens,
    check_conditions,
    check_medications,
    clean_barcode,
    days_left,
    eat_first,
    expiry_label,
    has_data,
    impact,
    num,
    rank_alternatives,
    slim,
    storage_tip,
)


def test_clean_barcode_valid_and_invalid():
    assert clean_barcode("3017620422003") == "3017620422003"
    assert clean_barcode(" 301-762-042-2003 ") == "3017620422003"
    assert clean_barcode("12345678") == "12345678"
    assert clean_barcode("123456789012") == "123456789012"
    assert clean_barcode("12345678901234") == "12345678901234"
    assert clean_barcode("12345") is None
    assert clean_barcode("") is None
    assert clean_barcode(None) is None


def test_num_and_has_data():
    assert num({"sugars_100g": "12.5"}, "sugars_100g") == 12.5
    assert num({"sugars_100g": None}, "sugars_100g") is None
    assert num({}, "sugars_100g") is None

    assert has_data({"ingredients_text": "water, sugar"}) is True
    assert has_data({"allergens_tags": ["en:milk"]}) is True
    assert has_data({"ingredients_text": "", "allergens_tags": []}) is False
    assert has_data({}) is False


def test_check_allergens_false_positives_and_matches():
    # Cocoa butter and eggplant should not trigger Milk or Eggs false positives
    product = {
        "ingredients_text": "cocoa butter, eggplant, salt",
        "allergens_tags": [],
        "traces_tags": [],
    }
    assert check_allergens(product, ["Milk", "Eggs"]) == []

    # Declared allergen beats traces and ingredient keywords
    declared_prod = {
        "ingredients_text": "hazelnut, milk",
        "allergens_tags": ["en:milk", "en:nuts"],
        "traces_tags": ["en:milk"],
    }
    hits = check_allergens(declared_prod, ["Milk", "Tree nuts"])
    assert hits == [("Milk", "CONTAINS"), ("Tree nuts", "CONTAINS")]

    # Traces and keyword match
    trace_prod = {
        "ingredients_text": "wheat flour, almond oil",
        "allergens_tags": [],
        "traces_tags": ["en:soybeans"],
    }
    assert check_allergens(trace_prod, ["Soy", "Tree nuts"]) == [
        ("Soy", "MAY CONTAIN traces"),
        ("Tree nuts", "POSSIBLE (found in ingredient text)"),
    ]


def test_check_conditions_missing_vs_flagged():
    product = {"nutriments": {"sugars_100g": 15.0, "salt_100g": 0.2}}
    hits, missing = check_conditions(product, ["Diabetes", "Hypertension"])
    assert hits == [("Diabetes", "High sugar (>10 g/100g)")]
    assert missing == []

    incomplete = {"nutriments": {"sugars_100g": 4.0}}
    hits2, missing2 = check_conditions(incomplete, ["Diabetes", "Hypertension"])
    assert hits2 == []
    assert missing2 == ["Hypertension"]


def test_check_medications():
    product = {
        "product_name": "Fresh spinach salad",
        "ingredients_text": "spinach, walnuts",
        "categories_tags": ["en:salads"],
    }
    meds = check_medications(product, ["Warfarin", "Statins"])
    assert len(meds) == 1
    assert meds[0][0] == "Warfarin"


def test_assess_verdict_states():
    # Empty profile -> no_profile
    level, _, _, _ = assess({"ingredients_text": "sugar"}, [], [], [])
    assert level == "no_profile"

    # Allergen selected, no data -> unknown
    level, _, _, _ = assess({}, ["Milk"], [], [])
    assert level == "unknown"

    # Allergen hit -> unsafe
    level, a_hits, _, _ = assess({"allergens_tags": ["en:milk"]}, ["Milk"], [], [])
    assert level == "unsafe"
    assert len(a_hits) == 1

    # Condition hit without allergen hit -> caution
    level, _, c_hits, _ = assess(
        {"ingredients_text": "sugar", "nutriments": {"sugars_100g": 20}},
        ["Milk"],
        ["Diabetes"],
        [],
    )
    assert level == "caution"
    assert len(c_hits) == 1

    # Safe and verified -> ok
    level, a_hits, c_hits, missing = assess(
        {"ingredients_text": "water, salt", "nutriments": {"sugars_100g": 0, "salt_100g": 0.5}},
        ["Milk"],
        ["Diabetes", "Hypertension"],
        [],
    )
    assert level == "ok"
    assert not a_hits and not c_hits and not missing


def test_storage_tip_and_slim():
    tip = storage_tip({"product_name": "Greek Yogurt", "categories_tags": ["en:dairies"]})
    assert "4 °C" in tip
    assert "label" in storage_tip({"product_name": "Mystery item", "categories_tags": []}).lower()

    big = {
        "code": "123",
        "product_name": "Test",
        "nutriments": {"sugars_100g": 5.0, "fiber_100g": 99.0},
        "extra_field": "drop me",
    }
    s = slim(big)
    assert "extra_field" not in s
    assert "fiber_100g" not in s["nutriments"]
    assert s["nutriments"]["sugars_100g"] == 5.0


def test_expiry_impact_eat_first_and_alternatives():
    today = date(2026, 11, 29)
    items = [
        {
            "id": 1,
            "name": "Expired milk",
            "expiry": (today - timedelta(days=2)).isoformat(),
            "grams": 500,
            "price": 2.0,
            "status": "active",
            "product": {"ingredients_text": "milk", "allergens_tags": ["en:milk"]},
        },
        {
            "id": 2,
            "name": "Unsafe nut bar",
            "expiry": (today + timedelta(days=1)).isoformat(),
            "grams": 100,
            "price": 1.5,
            "status": "active",
            "product": {"ingredients_text": "almonds", "allergens_tags": ["en:nuts"]},
        },
        {
            "id": 3,
            "name": "Safe rice",
            "expiry": (today + timedelta(days=2)).isoformat(),
            "grams": 1000,
            "price": 3.0,
            "status": "active",
            "product": {"ingredients_text": "rice"},
        },
        {
            "id": 4,
            "name": "Ate pasta",
            "expiry": (today + timedelta(days=5)).isoformat(),
            "grams": 400,
            "price": 2.0,
            "status": "eaten",
            "product": {"ingredients_text": "wheat"},
        },
        {
            "id": 5,
            "name": "Binned bread",
            "expiry": (today - timedelta(days=1)).isoformat(),
            "grams": 300,
            "price": 1.0,
            "status": "wasted",
            "product": {"ingredients_text": "wheat"},
        },
    ]

    assert days_left(items[2], today=today) == 2
    assert "2 day(s) left" in expiry_label(2)
    assert "Expired 2 day(s) ago" in expiry_label(-2)

    # eat_first filters out expired and unsafe items
    picks = eat_first(items, ["Tree nuts"], [], today=today)
    assert [p["name"] for p in picks] == ["Safe rice"]

    # impact calculates saved (eaten), wasted, and at-risk (0..3 days active)
    saved, wasted, risk = impact(items, co2_per_kg=2.5, at_risk_days=3, today=today)
    assert saved["kg"] == pytest.approx(0.4)
    assert saved["money"] == pytest.approx(2.0)
    assert saved["co2"] == pytest.approx(1.0)
    assert wasted["kg"] == pytest.approx(0.3)
    assert risk["items"] == 2  # Unsafe nut bar (1d) + Safe rice (2d)
    assert risk["kg"] == pytest.approx(1.1)

    # rank_alternatives filters unsafe/no-data and sorts by Nutri-Score
    candidates = [
        {"code": "a", "product_name": "Grade C", "ingredients_text": "oats", "nutriscore_grade": "c"},
        {"code": "b", "product_name": "Grade A", "ingredients_text": "oats", "nutriscore_grade": "a"},
        {"code": "c", "product_name": "Has milk", "ingredients_text": "milk", "nutriscore_grade": "a"},
        {"code": "d", "product_name": "No data", "ingredients_text": "oats", "nutriscore_grade": "a"},
    ]
    ranked = rank_alternatives(candidates, ["Milk"], [], exclude_code="b")
    assert [p["product_name"] for p in ranked] == ["Grade C"]
