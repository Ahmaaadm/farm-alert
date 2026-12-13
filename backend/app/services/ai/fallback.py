"""Advice without the AI: written from the crop's rules (the crop_rules table).

Used when there is no AI key, when the AI can't be reached, or when its answer was rejected
twice. It gives the same kind of answer as the AI (same fields), in English or Arabic:
- level normal: "keep monitoring as usual"
- level watch:  the crop's action_if_watch
- level stress: the crop's action_if_stress
- irrigated field: + the crop's note_if_irrigated
The "Why" is the forecast's own reasons, and the confidence comes from the similar past
seasons: the more of them agree with the forecast, the higher the confidence.
"""
import re

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]

DISCLAIMER = {
    "en": "Decision support only. Please confirm with a local agronomist before acting.",
    "ar": "هذه أداة لدعم القرار فقط. يُرجى التأكد مع مهندس زراعي محلي قبل اتخاذ أي إجراء.",
}
TEXT = {
    "en": {
        "summary": {"normal": "Vegetation is expected to stay close to normal next month.",
                    "watch": "Vegetation may fall below normal next month; keep a close watch.",
                    "stress": "Vegetation is expected to be under drought stress next month."},
        "monitor": "Keep monitoring the crop and soil moisture as usual",
        "monitor_reason": "The forecast is normal, so only light monitoring is needed",
        "rule_reason": "Crop guidance for {crop} at the {level} level",
        "irrig_reason": "You said the field is irrigated",
        "evidence": "{s} of {t} similar past seasons in this district turned into stress the next month "
                    "({w} of {t} watch or stress).",
        "no_evidence": "No similar past seasons are available for this month.",
        "sensitive": "The forecast month falls in the sensitive period of {crop} ({months}).",
    },
    "ar": {
        "summary": {"normal": "من المتوقع أن يبقى الغطاء النباتي قريبًا من المعدل الطبيعي الشهر المقبل.",
                    "watch": "قد ينخفض الغطاء النباتي عن المعدل الطبيعي الشهر المقبل؛ تابع الوضع عن كثب.",
                    "stress": "من المتوقع أن يتعرض الغطاء النباتي لإجهاد الجفاف الشهر المقبل."},
        "monitor": "واصل مراقبة المحصول ورطوبة التربة كالمعتاد",
        "monitor_reason": "التوقع طبيعي، لذلك تكفي المراقبة الخفيفة",
        "rule_reason": "إرشادات المحصول ({crop}) لمستوى {level}",
        "irrig_reason": "ذكرت أن الحقل مروي",
        "evidence": "{s} من أصل {t} مواسم سابقة مشابهة في هذا القضاء تحولت إلى إجهاد في الشهر التالي "
                    "({w} من أصل {t} مراقبة أو إجهاد).",
        "no_evidence": "لا توجد مواسم سابقة مشابهة متاحة لهذا الشهر.",
        "sensitive": "شهر التوقع يقع ضمن الفترة الحساسة لمحصول {crop} ({months}).",
    },
}
LEVEL_AR = {"normal": "طبيعي", "watch": "مراقبة", "stress": "إجهاد"}
CROP_AR = {"wheat": "القمح", "olives": "الزيتون", "potatoes": "البطاطا", "apples": "التفاح", "grapes": "العنب",
           "citrus": "الحمضيات", "vegetables": "الخضار", "fruit trees": "الأشجار المثمرة"}


def _month_index(token: str) -> int | None:
    t = token.strip().lower()[:3]
    return MONTHS.index(t) + 1 if t in MONTHS else None


def in_sensitive_period(sensitive_months: str | None, target_month: str) -> bool | None:
    """True/False if `sensitive_months` is parseable ('Feb-May', 'Apr-Jun and Sep-Oct',
    'All year'), else None. target_month is 'YYYY-MM'."""
    if not sensitive_months:
        return None
    text = sensitive_months.strip().lower()
    month = int(target_month[5:7])
    if text in ("all year", "whole year"):
        return True
    parts = [p.strip() for p in re.split(r"\band\b|,", text) if p.strip()]
    found = False
    for part in parts:
        m = re.fullmatch(r"([a-z]{3,})\s*-\s*([a-z]{3,})", part)
        if m:
            a, b = _month_index(m.group(1)), _month_index(m.group(2))
            if a is None or b is None:
                return None
            found = True
            months = range(a, b + 1) if a <= b else list(range(a, 13)) + list(range(1, b + 1))
            if month in months:
                return True
        elif _month_index(part) and len(part) <= 9:
            found = True
            if _month_index(part) == month:
                return True
        else:
            return None          # free text such as "Depends on planting"
    return False if found else None


def _split_actions(text: str | None) -> list[str]:
    parts = [a.strip().rstrip(".") for a in (text or "").split(";") if a.strip()]
    return [p[0].upper() + p[1:] for p in parts]      # each action starts with a capital letter


def confidence_from_evidence(level: str, stressed: int, watch_or_stress: int) -> str:
    """Agreement between the forecast and the similar seasons."""
    if level == "stress":
        return "high" if stressed >= 3 else "low" if watch_or_stress == 0 else "medium"
    if level == "watch":
        return "high" if watch_or_stress >= 3 else "low" if watch_or_stress == 0 else "medium"
    return "high" if watch_or_stress == 0 else "low" if stressed >= 3 else "medium"


def fallback_recommendation(context: dict, crop_rule: dict) -> dict:
    """Same schema as the LLM output, built from the crop rule only."""
    lang = context.get("language", "en")
    T = TEXT[lang]
    level = context["forecast"]["level"]
    crop = context["user"]["crop"]
    if lang == "ar":
        crop = CROP_AR.get(crop, crop)
    irrigated = context["user"]["irrigated"]
    level_name = LEVEL_AR[level] if lang == "ar" else level

    if level == "normal":
        actions = [{"action": T["monitor"], "reason": T["monitor_reason"]}]
    else:
        rule_text = crop_rule["action_if_stress"] if level == "stress" else crop_rule["action_if_watch"]
        reason = T["rule_reason"].format(crop=crop, level=level_name)
        actions = [{"action": a, "reason": reason} for a in _split_actions(rule_text)]
    if irrigated and crop_rule.get("note_if_irrigated"):
        actions.append({"action": crop_rule["note_if_irrigated"].strip().rstrip("."), "reason": T["irrig_reason"]})
    actions = actions[: (2 if level == "normal" else 3)]

    why = list(context.get("drivers", []))[:3] or [T["summary"][level]]
    if context.get("in_sensitive_period"):
        why = (why + [T["sensitive"].format(crop=crop, months=crop_rule.get("sensitive_months"))])[:3]

    sim = context.get("similar_seasons") or {}
    total = sim.get("total", 0)
    if total:
        evidence = T["evidence"].format(s=sim["stressed"], w=sim.get("watch_or_stress", 0), t=total)
    else:
        evidence = T["no_evidence"]
    return {"level": level, "summary": T["summary"][level], "why": why, "evidence": evidence,
            "actions": actions,
            "confidence": confidence_from_evidence(level, sim.get("stressed", 0), sim.get("watch_or_stress", 0)),
            "disclaimer": DISCLAIMER[lang]}
