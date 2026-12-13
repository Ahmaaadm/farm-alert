"""Everything that uses AI.

provider.py     talks to the AI model (Gemini, OpenAI or Claude, chosen in .env)
farm_advice.py  "Check my farm": turns a forecast into advice, and checks the AI's answer
fallback.py     the same advice written from the crop rules, when the AI can't be used
questions.py    "Get advice": answers short farming questions, refuses everything else
"""
