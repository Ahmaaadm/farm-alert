"""The "Why" of a forecast: turns the stored reasons into sentences, in English or Arabic.

The ML pipeline (ml/predict.py) saves, with every forecast, the reasons that moved it most.

Each stored reason has: feature (a reason key such as "greenness_now"), label, value,
normal, unit ("ndvi" | "mm" | "c"), month (1-12), span (1, 3 or 6 months), shap, direction.
The "Why" list is always: 2 reasons pushing toward stress + 1 pushing toward normal,
each shown next to its normal value, e.g.
    "Greenness this month: 0.22 (normal for September here: 0.26)"
"""

MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August",
             "September", "October", "November", "December"]
MONTHS_AR = ["كانون الثاني", "شباط", "آذار", "نيسان", "أيار", "حزيران", "تموز", "آب",
             "أيلول", "تشرين الأول", "تشرين الثاني", "كانون الأول"]

LABELS_AR = {
    "greenness_now": "الاخضرار هذا الشهر",
    "greenness_last_month": "الاخضرار الشهر الماضي",
    "greenness_last_year": "الاخضرار في الشهر نفسه من العام الماضي",
    "rain_month": "أمطار هذا الشهر",
    "rain_3m": "أمطار آخر 3 أشهر",
    "rain_6m": "أمطار آخر 6 أشهر",
    "temperature": "حرارة هذا الشهر",
}
TOWARD = {"en": {"negative": "pushes toward stress", "positive": "pushes toward normal"},
          "ar": {"negative": "يدفع نحو الإجهاد", "positive": "يدفع نحو الوضع الطبيعي"}}
STRENGTH = {"en": {"strong": "strong effect", "moderate": "moderate effect", "small": "small effect"},
            "ar": {"strong": "تأثير قوي", "moderate": "تأثير متوسط", "small": "تأثير صغير"}}


def strength(shap: float) -> str:
    """How much this reason moved the forecast (in NDVI units)."""
    a = abs(shap or 0)
    return "strong" if a >= 0.02 else "moderate" if a >= 0.005 else "small"


def _number(value: float | None, unit: str, lang: str) -> str:
    if value is None:
        return "n/a"
    if unit == "mm":
        return f"{value:.0f} {'ملم' if lang == 'ar' else 'mm'}"
    if unit == "c":
        return f"{value:.1f} °C"
    return f"{value:.2f}"


def value_text(d: dict, lang: str = "en") -> str:
    return _number(d.get("value"), d.get("unit", "ndvi"), lang)


def normal_text(d: dict, lang: str = "en") -> str | None:
    """'normal for September here: 0.26' (or for a 3/6-month period)."""
    if d.get("normal") is None:
        return None
    n = _number(d["normal"], d.get("unit", "ndvi"), lang)
    span, month = d.get("span", 1), d.get("month")
    if lang == "ar":
        when = f"لشهر {MONTHS_AR[month - 1]}" if span == 1 and month else f"لهذه الأشهر الـ{span}"
        return f"المعدل هنا {when}: {n}"
    when = f"for {MONTHS_EN[month - 1]}" if span == 1 and month else f"for these {span} months"
    return f"normal {when} here: {n}"


def label(d: dict, lang: str = "en") -> str:
    return LABELS_AR.get(d["feature"], d["label"]) if lang == "ar" else d["label"]


def format_drivers(drivers: list[dict], lang: str = "en") -> list[dict]:
    """The reasons for the API: label, value, normal, direction and strength as text."""
    out = []
    for d in drivers:
        s = strength(d.get("shap", 0))
        out.append({"feature": d["feature"], "label": label(d, lang), "value": d.get("value"),
                    "normal": d.get("normal"), "value_text": value_text(d, lang),
                    "normal_text": normal_text(d, lang), "direction": d["direction"],
                    "toward": TOWARD[lang][d["direction"]], "strength": s, "strength_text": STRENGTH[lang][s]})
    return out


def driver_sentences(drivers: list[dict], lang: str = "en") -> list[str]:
    """'Greenness this month: 0.22 (normal for September here: 0.26) - pushes toward stress'
    One sentence per reason, for the AI context and the rule-based fallback."""
    sentences = []
    for d in format_drivers(drivers, lang):
        normal = f" ({d['normal_text']})" if d["normal_text"] else ""
        sentences.append(f"{d['label']}: {d['value_text']}{normal} - {d['toward']} ({d['strength_text']})")
    return sentences
