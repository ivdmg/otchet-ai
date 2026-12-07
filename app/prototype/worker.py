"""One PostgreSQL-backed worker: python -m app.prototype.worker.

External calls happen outside transactions. Each commit checks a fencing token.
Unknown usage/timeouts are conservatively charged; checkpoints survive restart.
"""
import argparse
import time
from pydantic import ValidationError
from sqlalchemy import or_, select, text
from .config import cfg
from .db import counter
from .models import DB, Document, Job, Order, now, uid
from .providers import ai_provider, ProviderError
from .schemas import Plan
from . import bonus, documents, payments


CALL_RESERVE = 3500
MAX_ATTEMPTS = cfg.AI_MAX_ATTEMPTS


def claim():
    with DB.begin() as db:
        job = db.scalar(select(Job).where(Job.state.in_(['queued','running','retry']),
                       Job.retry_at <= now(), Job.lease_until <= now())
                       .order_by(Job.created, Job.id).with_for_update(skip_locked=True).limit(1))
        if not job:
            return None
        job.state = 'running'
        job.attempt_token = uid()
        job.lease_until = now()+180
        job.heartbeat = now()
        return job.id, job.attempt_token


def fenced(db, id, token):
    job = db.scalar(select(Job).where(Job.id == id).with_for_update())
    if not job or job.attempt_token != token or job.lease_until <= now() or job.state != 'running':
        raise ProviderError('lease_lost')
    return job


def reserve_call(db, job):
    if job.charged+CALL_RESERVE > job.budget:
        raise ProviderError('job_token_budget_exhausted')
    minute_key = f'tpm:{now()//60}'
    minute = counter(db, minute_key)
    if minute.value+CALL_RESERVE > cfg.TPM:
        raise ProviderError('local_token_rate_limit', True, 61-now()%60)
    minute.value += CALL_RESERVE
    daily = counter(db, f'execution:{now()//86400}')
    if daily.value+CALL_RESERVE > cfg.DAILY_TOKENS:
        raise ProviderError('local_token_rate_limit', True, 86401-now()%86400)
    daily.value += CALL_RESERVE
    job.charged += CALL_RESERVE
    job.heartbeat = now()
    job.lease_until = now()+180
    return minute_key


def fail(id, token, exc):
    with DB.begin() as db:
        job = db.scalar(select(Job).where(Job.id == id).with_for_update())
        if not job or job.attempt_token != token or job.state != 'running':
            return
        if exc.code == 'lease_lost':
            return
        job.error = exc.code
        diagnostics = exc.diagnostics
        if exc.code in ('invalid_document_content','ai_section_too_long'):
            diagnostics = {'code':exc.code,'stage':job.stage,**diagnostics}
        if diagnostics:
            job.metrics = {**job.metrics,'last_error':diagnostics}
        job.heartbeat = now()
        job.lease_until = 0
        if exc.code == 'local_token_rate_limit':
            job.state = 'retry'
            job.retry_at = now()+exc.retry_after
            return
        job.attempts += 1
        from .catalog import CATALOG
        doc_type = db.get(Document,job.document_id).doc_type
        attempts = min(MAX_ATTEMPTS,1+CATALOG[doc_type]['repair_attempts'])
        if exc.retryable and job.attempts < attempts and job.charged+CALL_RESERVE <= job.budget:
            job.state = 'retry'
            job.retry_at = now()+max(exc.retry_after, min(300, 15*2**job.attempts))
            return
        doc = db.get(Document, job.document_id)
        from .recovery import PAUSABLE,settle_failure
        formatting = job.stage in ('validation','docx','pdf')
        if job.kind=='document' and exc.code in PAUSABLE and (formatting or job.budget-job.charged>=CALL_RESERVE):
            job.state,doc.state='paused','paused'
            job.retry_at=now()+exc.retry_after if exc.retryable else 0
            doc.expires,doc.delivery_id=now()+86400,doc.delivery_id or uid()
            if job.order_id: db.get(Order,job.order_id).state='paused'
            return
        if job.kind=='plan' and doc.plan:
            job.state,doc.state='failed','plan_ready'
            return
        settle_failure(db,job,doc,exc.code)


def run_one(provider=None):
    claimed = claim()
    if not claimed:
        return False
    id, token = claimed
    try:
        with DB.begin() as db:
            job = fenced(db,id,token)
            doc = db.get(Document,job.document_id)
            if job.kind == 'plan':
                key, heading = 'plan', 'plan'
            else:
                key, heading, _ = next((s for s in documents.job_pipeline(job,doc) if s[0] not in job.steps), (None,None,None))
                if key is None:
                    raise ProviderError('checkpoint_inconsistent')
            job.stage = key
            if key not in ('validation','docx','pdf'):
                minute_key = reserve_call(db,job)
            topic, plan = doc.topic, doc.approved_plan or {}
            active_provider = provider or ai_provider(model=job.model)
            steps = dict(job.steps)
            settings = dict(doc.settings)
        # No SQL transaction spans the AI request.
        if key not in ('validation','docx','pdf'):
            if job.kind != 'plan':
                settings = documents.generation_settings(settings,plan,key,job.units or None)
                word_limit = round(settings['target_words']*1.15)
                last_error = job.metrics.get('last_error') or {}
                if last_error.get('stage') == key:
                    if last_error.get('code') == 'ai_section_too_long':
                        settings['target_words'] = max(20,round(settings['target_words']*(0.65**max(1,job.attempts))))
                    repair = {
                        'missing_table': 'Предыдущая попытка пропустила обязательную таблицу. Заполни поле table.',
                        'unexpected_material': 'Предыдущая попытка добавила материал неподходящего типа. Используй только разрешённый тип.',
                        'oversized_table': 'Умести таблицу в десять строк и пять столбцов. Не более 100 символов в ячейке.',
                        'bibliography_count': 'Исправь число источников. Каждый источник должен встречаться один раз.',
                        'section_schema': 'Проверь структуру JSON и типы полей по образцу. paragraphs должен содержать строки с текстом.',
                    }.get(last_error.get('category'))
                    if repair:
                        settings['repair_instruction'] = repair
            started = time.monotonic()
            result, usage = active_provider.generate(topic,plan.get('chapters',[]),heading,settings=settings)
            # Charge known usage even if content needs a bounded repair attempt.
            with DB.begin() as db:
                saved_job = fenced(db,id,token)
                unused = max(0,CALL_RESERVE-usage)
                saved_job.charged -= unused
                if unused:
                    counter(db,minute_key).value -= unused
                saved_job.usage += usage
                saved_job.metrics = {**saved_job.metrics,key:{'tokens':usage,'seconds':round(time.monotonic()-started,3)}}
            if key == 'plan':
                result = Plan.model_validate(result).model_dump()
                if len(result['chapters']) != settings.get('chapters',2):
                    raise ProviderError('chapter_count_mismatch',True,15)
            else:
                if not settings.get('allow_footnote') and isinstance(result,dict):
                    result.pop('footnote', None)
                try:
                    result = documents.Content.model_validate(result).checked().model_dump()
                except (ValueError, ValidationError):
                    raise ProviderError('invalid_document_content',True,15,{'category':'section_schema'}) from None
                materials=[name for name in ('table','formula','listing') if result.get(name)]
                if materials and materials!=[settings.get('material_kind','none')]:
                    raise ProviderError('invalid_document_content',True,15,{'category':'unexpected_material'})
                if settings.get('material_kind')=='table' and not result.get('table'):
                    raise ProviderError('invalid_document_content',True,15,{'category':'missing_table'})
                if result.get('table') and (len(result['table']['headers'])>5 or len(result['table']['rows'])>10 or
                    any(len(cell)>100 for row in result['table']['rows'] for cell in row)):
                    raise ProviderError('invalid_document_content',True,15,{'category':'oversized_table'})
                from .layout import content_paragraphs
                paragraphs = content_paragraphs(result,heading)
                if settings.get('source_count'):
                    import re
                    references = {re.sub(r'^\d+[.)]\s+', '', p).strip().casefold() for p in paragraphs}
                    if len(paragraphs) != settings['source_count'] or len(references) != len(paragraphs):
                        raise ProviderError('invalid_document_content',True,15,{'category':'bibliography_count'})
                if sum(len(p) for p in paragraphs) < 80:
                    raise ProviderError('ai_section_empty',True,15)
                if sum(len(p.split()) for p in paragraphs) > word_limit:
                    raise ProviderError('ai_section_too_long',True,15)
            with DB.begin() as db:
                job = fenced(db,id,token)
                doc = db.get(Document,job.document_id)
                job.steps = {**job.steps,key:result}
                # Latency is operational metadata; never copy generated text into logs.
                job.heartbeat = now()
                if key == 'plan':
                    doc.plan = result
                    doc.plan_revision += 1
                    doc.state = 'plan_ready'
                    job.state,job.stage = 'completed','plan_ready'
                else:
                    doc.state = 'generating'
                    job.state = 'queued'
                job.error = None
                job.metrics = {name: value for name,value in job.metrics.items() if name != 'last_error'}
                job.attempts = 0
                job.retry_at,job.lease_until,job.heartbeat = 0,0,now()
        elif key == 'validation':
            # Parse every saved section, then assemble and reopen an actual DOCX.
            documents.build(doc,steps,job.units or None)
            with DB.begin() as db:
                job = fenced(db,id,token)
                job.steps = {**job.steps,'validation':{'checked':True,'sources_verified':False}}
                job.state,job.stage,job.lease_until = 'queued','formatting',0
                job.error = None
        elif key == 'docx':
            data = documents.build(doc,steps,job.units or None)
            with DB.begin() as db:
                job = fenced(db,id,token)
                doc = db.get(Document,job.document_id)
                documents.store(doc,data,token)
                documents.read(doc)
                job.steps = {**job.steps,'docx':{'sha256':doc.file_hash,'bytes':len(data)}}
                job.state,job.stage,job.lease_until = 'queued','pdf',0
        else:
            documents.convert_pdf(doc)
            with DB.begin() as db:
                job = fenced(db,id,token)
                saved = db.scalar(select(Document).where(Document.id == job.document_id).with_for_update())
                saved.pdf_path,saved.pdf_hash,saved.actual_pages = doc.pdf_path,doc.pdf_hash,doc.actual_pages
                saved.file_hash,saved.file_bytes = doc.file_hash,doc.file_bytes
                saved.file_path = doc.file_path
                saved.delivery_id,saved.expires = uid(),now()+documents.DELIVERY_TTL
                documents.read(saved)
                documents.read_pdf(saved)
                order = db.scalar(select(Order).where(Order.id == job.order_id).with_for_update())
                job.steps = {k:{'verified':True} for k in job.steps}
                job.units = [{k:v for k,v in unit.items() if k != 'heading'} for unit in job.units]
                job.steps = {**job.steps,'pdf':{'sha256':saved.pdf_hash,'actual_pages':saved.actual_pages}}
                job.state,job.stage,job.lease_until,job.error = 'completed','completed',0,None
                job.heartbeat = now()
                saved.state = 'completed'
                # Full outline/body are temporary; completed library is metadata only.
                saved.plan = saved.approved_plan = None
                prefix = 'simulated_' if order.receipt_status == 'simulated_no_charge' else ''
                order.state = (prefix+'refund' if prefix and order.refunded == order.amount else
                               prefix+'partial_refund' if prefix and order.refunded else
                               'refunded' if order.refunded == order.amount else
                               'partially_refunded' if order.refunded else 'completed')
                if order.method == 'bonus':
                    bonus.change(db,order.user_id,'capture:'+order.id,'capture',order.amount,order.id)
                else:
                    bonus.cashback(db,order)
                    bonus.qualify(db,order)
    except ProviderError as exc:
        fail(id,token,exc)
    except (ValueError, ValidationError, StopIteration):
        fail(id,token,ProviderError('invalid_document_content',True,15,{'category':'assembly'}))
    except Exception:
        # Do not log provider payloads, user text, tokens, or database URLs.
        fail(id,token,ProviderError('worker_internal_error',True,30))
    return True


def tick(provider=None,gateway=None):
    payments.reconcile(gateway)
    with DB.begin() as db:
        bonus.mature(db)
        documents.expire(db)
        from .ai_budget import reconcile_idle
        from .recovery import expire_pauses
        expire_pauses(db)
        reconcile_idle(db)
    return run_one(provider)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--once',action='store_true')
    args = parser.parse_args()
    # Single coordinator, with DB leases as an additional fencing layer.
    with DB() as lock_db:
        if not lock_db.scalar(text('SELECT pg_try_advisory_lock(7140321)')):
            raise SystemExit('Another worker is active')
        print('AI GostDoc sandbox worker active; no secrets or generated text are logged.',flush=True)
        while True:
            try:
                worked = tick()
            except Exception:
                print('Worker tick failed; state preserved, retrying.',flush=True)
                worked = False
            if args.once:
                break
            time.sleep(1 if worked else 3)


if __name__ == '__main__':
    main()
