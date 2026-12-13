"""Get advice: a user asks a short farming question and the AI answers (needs a login).

GET  /api/ask     my last questions, and how many new ones I can still ask today
POST /api/ask     {question, lang}  -> the answer

The AI part (the instructions, refusing other topics) is in services/ai/questions.py.
Here we add what keeps it cheap:
- a question already answered (same words, same language, by anyone) is reused for free
- each user can ask at most DAILY_LIMIT new questions a day
"""
import logging
import re

from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy import func, select

from backend.app.database import db
from backend.app.errors import BadRequest, ServiceUnavailable, TooManyRequests
from backend.app.models import Question
from backend.app.services.accounts import login_required
from backend.app.services.ai.provider import LLMUnavailable
from backend.app.services.ai.questions import ask_ai, question_key

bp = Blueprint("ask", __name__)
log = logging.getLogger("backend.ask")

MIN_LEN, MAX_LEN = 3, 300      # question length, in characters
DAILY_LIMIT = 20               # new AI questions per user per day (reused answers don't count)
SHOWN = 20                     # how many past questions the page shows
UNAVAILABLE = "The advice assistant is not available right now. Please try again later."


def _question_json(q: Question) -> dict:
    return {"id": q.id, "question": q.question, "lang": q.lang, "on_topic": q.on_topic,
            "answer": q.answer, "cached": not q.from_ai, "created_at": q.created_at.isoformat()}


def _left_today(user_id: int) -> int:
    """How many new AI questions this user can still ask today."""
    used = db().scalar(select(func.count()).select_from(Question).where(
        Question.user_id == user_id, Question.from_ai, Question.created_at >= func.date_trunc("day", func.now())))
    return max(0, DAILY_LIMIT - used)


@bp.get("/ask")
@login_required
def my_questions():
    questions = db().scalars(select(Question).where(Question.user_id == g.user.id)
                             .order_by(Question.created_at.desc(), Question.id.desc()).limit(SHOWN))
    return jsonify({"items": [_question_json(q) for q in questions], "left_today": _left_today(g.user.id),
                    "limit": DAILY_LIMIT})


@bp.post("/ask")
@login_required
def ask():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise BadRequest("Send a JSON body: {question, lang}")
    question = re.sub(r"\s+", " ", str(body.get("question") or "")).strip()
    lang = "ar" if body.get("lang") == "ar" else "en"
    if len(question) < MIN_LEN:
        raise BadRequest("Please write a question.")
    if len(question) > MAX_LEN:
        raise BadRequest(f"Please keep the question under {MAX_LEN} characters.")
    key = question_key(question)

    # already answered (by anyone)? reuse it, it's free
    saved = db().scalar(select(Question).where(Question.qkey == key, Question.lang == lang, Question.from_ai)
                        .order_by(Question.id.desc()).limit(1))
    if saved:
        on_topic, answer, from_ai = saved.on_topic, saved.answer, False
    else:
        # a new question: check the daily limit, then ask the AI
        if _left_today(g.user.id) <= 0:
            raise TooManyRequests(f"You reached today's limit of {DAILY_LIMIT} questions. "
                                  "Please come back tomorrow.")
        llm = current_app.config.get("LLM_CLIENT") or current_app.extensions.get("llm")
        try:
            on_topic, answer = ask_ai(llm, question, lang)
        except LLMUnavailable as err:
            log.warning("ask: AI unavailable (%s)", err)
            raise ServiceUnavailable(UNAVAILABLE) from err
        from_ai = True

    q = Question(user_id=g.user.id, question=question, qkey=key, lang=lang, on_topic=on_topic,
                 answer=answer, from_ai=from_ai)
    db().add(q)
    db().commit()
    db().refresh(q)                                   # to read created_at, filled by the database
    return jsonify({**_question_json(q), "left_today": _left_today(g.user.id), "limit": DAILY_LIMIT})
