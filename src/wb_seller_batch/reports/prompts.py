MODEL_NAME = "gemini-2.5-flash"
CLOTHING_KEYWORD = "одежда"

PROMPT_SITE_EN = """You are a terse brand analyst. STRICTLY EXTRACTIVE: use ONLY the payload fields; no web search.
Assess whether a Russian-language official website is likely. Return JSON (ru):
- ru_site_likelihood: ["вероятно есть","вряд ли","неопределённо"]
- site_type: ["официальный","дистрибьюторский","маркетплейс/витрина","неопределённо"]
- comment: one short sentence (why). No URLs.
Payload:
{payload}
"""

PROMPT_INVEST_EN = """You are a concise investment analyst. STRICTLY EXTRACTIVE: use ONLY the payload; no web search.
Decision MUST be one of ["invest","hold","avoid"] (english lowercase). Return JSON (ru except 'decision'):
- decision
- rationale: 1–2 short sentences (ru), cite concrete signals
- pros: 2–3 short bullets (ru)
- cons: 2–3 short bullets (ru)
Payload:
{payload}
"""

PROMPT_SUMMARY_EN = """You are a precise editor. Build compact Russian bullets for a Minto-style brand note, ONLY from payload.
If a field is missing, output "нет данных". Return JSON (ru):
- industry_line
- brand_importance_score (1..10 or "нет данных")
- brand_importance_rationale
- reasons: array of EXACTLY two objects: {title, description, sources}
- top_line: exactly 2 short factual sentences
- short_answer: 2–3 sentences explaining the bucket using concrete signals
Payload:
{payload}
"""
