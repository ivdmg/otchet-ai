"""Unit economics for a 100 ₽ presentation.

All money is integer kopecks. The model is deliberately conservative: the owner
pays for one text-model pass per slide, one paid image per generated frame and
nothing else. Local template rendering and LibreOffice PDF are free.

Assumptions (change here, not in business logic):
- DeepSeek text model: $0.30 / 1M input tokens, $0.50 / 1M output tokens.
- 1 400 tokens for the plan, 1 100 tokens for each slide, 70/30 input/output.
- 1 ₽ per generated image is the planning price; 1.50 ₽ is the worst case used
  to size the per-deck image budget. A live 10-image probe measured 0.73 ₽.
- Acquiring (3.5%) and self-employed tax (6%) are shown separately because the
  sandbox charges nothing; they still matter for a real price of 100 ₽.
"""
from __future__ import annotations

PRICE_KOPECKS = 10_000
MIN_PROFIT_BPS = 5_000
IMAGE_COST_KOPECKS = 100
IMAGE_COST_WORST_KOPECKS = 150
USD_RUB = 90
LLM_INPUT_USD_PER_M = 0.30
LLM_OUTPUT_USD_PER_M = 0.50
PLAN_TOKENS = 1_400
SLIDE_TOKENS = 1_100
ACQUIRING_BPS = 350
TAX_BPS = 600


def llm_cost_kopecks(slides):
    tokens = PLAN_TOKENS + max(0, int(slides)) * SLIDE_TOKENS
    dollars = tokens * (0.7 * LLM_INPUT_USD_PER_M + 0.3 * LLM_OUTPUT_USD_PER_M) / 1_000_000
    return round(dollars * USD_RUB * 100)


def image_cost_kopecks(count, unit=IMAGE_COST_KOPECKS):
    return int(count) * int(unit)


def estimate(slides, images, *, unit=IMAGE_COST_KOPECKS, fees=True):
    slides, images = max(1, int(slides)), max(0, int(images))
    text = llm_cost_kopecks(slides)
    pictures = image_cost_kopecks(images, unit)
    payments = round(PRICE_KOPECKS * ACQUIRING_BPS / 10_000) if fees else 0
    tax = round(PRICE_KOPECKS * TAX_BPS / 10_000) if fees else 0
    cost = text + pictures + payments + tax
    profit = PRICE_KOPECKS - cost
    return {
        'price_kopecks': PRICE_KOPECKS,
        'llm_kopecks': text,
        'images_kopecks': pictures,
        'fees_kopecks': payments + tax,
        'cost_kopecks': cost,
        'profit_kopecks': profit,
        'margin_bps': round(10000 * profit / PRICE_KOPECKS),
        'meets_target': profit * 10_000 >= PRICE_KOPECKS * MIN_PROFIT_BPS,
    }


def image_budget(*, unit=IMAGE_COST_WORST_KOPECKS, slides=30):
    """Frames that still leave the target margin at the worst-case image price."""
    reserved = llm_cost_kopecks(slides) + round(PRICE_KOPECKS * (ACQUIRING_BPS + TAX_BPS) / 10_000)
    spare = PRICE_KOPECKS * (10_000 - MIN_PROFIT_BPS) // 10_000 - reserved
    return max(0, spare // max(1, unit))
