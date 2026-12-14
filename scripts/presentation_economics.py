"""Print the per-deck economics table for the owner (no network, no payments).

    .venv/bin/python scripts/presentation_economics.py
"""
from __future__ import annotations
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.prototype import economics,native_presentations as native
from app.prototype.config import cfg


def row(pages,template,unit):
    tasks=native.image_tasks({'presentation_template':template,'pages':pages})
    estimate=economics.estimate(pages,len(tasks),unit=unit)
    return f"{template:18} {len(tasks):3}  {estimate['cost_kopecks']/100:6.2f} ₽  " \
           f"{estimate['profit_kopecks']/100:6.2f} ₽  {estimate['margin_bps']/100:5.1f}%  " \
           f"{'ok' if estimate['meets_target'] else 'BELOW TARGET'}"


def main():
    print(f"Цена: {economics.PRICE_KOPECKS/100:.0f} ₽. Цель: не ниже {economics.MIN_PROFIT_BPS/100:.0f}% прибыли.")
    print(f"Бюджет картинок на колоду: {cfg.PRESENTATION_IMAGE_BUDGET} "
          f"(расчётный максимум при худшей цене: {economics.image_budget()}).\n")
    for unit,label in ((economics.IMAGE_COST_KOPECKS,'плановая цена картинки'),
                       (economics.IMAGE_COST_WORST_KOPECKS,'худшая цена картинки')):
        print(f"--- {label}: {unit/100:.2f} ₽ ---")
        print(f"{'шаблон':18} img   расход   прибыль  маржа")
        for pages in (10,30):
            print(f'слайдов: {pages}')
            for entry in native.catalog():
                print(' ',row(pages,entry['id'],unit))
        print()
    print('Штампованные допущения (правьте в app/prototype/economics.py):')
    print(f'  LLM: ${economics.LLM_INPUT_USD_PER_M}/1M вход, ${economics.LLM_OUTPUT_USD_PER_M}/1M выход, курс {economics.USD_RUB} ₽/$.')
    print(f'  Токены: план {economics.PLAN_TOKENS}, слайд {economics.SLIDE_TOKENS}.')
    print(f'  Эквайринг {economics.ACQUIRING_BPS/100:.1f}%, налог {economics.TAX_BPS/100:.1f}%.')


if __name__=='__main__':
    main()
