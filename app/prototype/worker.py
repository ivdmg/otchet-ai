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
from .providers import ai_provider, ProviderError, presentation_call_settings
from .schemas import Plan, SlideContent, NativeSlideContent, validate_plan
from . import bonus, documents, payments, speech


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
        formatting = job.stage in ('validation','docx','pptx','pdf','speech')
        images = doc_type=='presentation' and job.stage.startswith('image_')
        if job.kind=='document' and exc.code in PAUSABLE and (formatting or images or job.budget-job.charged>=CALL_RESERVE):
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
        with DB.begin() as check_db:
            checked_job = fenced(check_db,id,token)
            checked_doc = check_db.get(Document,checked_job.document_id)
            is_presentation = checked_doc.doc_type == 'presentation' and checked_job.kind == 'document'
        if is_presentation:
            run_presentation_step(id,token,provider)
            return True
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
                result = validate_plan(result,settings.get('doc_type','abstract'),settings.get('pages'))
                if settings.get('doc_type') != 'presentation' and len(result['chapters']) != settings.get('chapters',2):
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



def run_presentation_step(id, token, provider=None):
    """One fenced, checkpointed unit. An ambiguous image request is never repeated."""
    import hashlib
    import os
    from pathlib import Path
    from . import presentations,native_presentations
    with DB.begin() as db:
        job = fenced(db,id,token)
        doc = db.get(Document,job.document_id)
        settings,plan,steps = dict(doc.settings),doc.approved_plan,dict(job.steps)
        native=native_presentations.is_native(settings)
        layouts=native_presentations.select_layouts(settings,plan) if native else None
        tasks=native_presentations.image_tasks(settings,plan) if native else [
            {'key':f'image_{i+1}','slide_index':i,'slot_id':None,'size':'1024x1024'} for i in range(settings['pages'])]
        if native:
            frozen_layouts=job.metrics.get('native_layouts')
            frozen_tasks=job.metrics.get('native_image_tasks')
            if frozen_layouts is not None and (frozen_layouts!=layouts or frozen_tasks!=tasks):
                raise ProviderError('invalid_document_content',False,diagnostics={'category':'template_changed'})
            if frozen_layouts is None:
                job.metrics={**job.metrics,'native_layouts':layouts,'native_image_tasks':tasks}
            if len(layouts)!=settings['pages'] or {t['key'] for t in tasks}!={u['key'] for u in job.units if u['key'].startswith('image_')}:
                raise ProviderError('checkpoint_inconsistent')
        key,heading,_ = next(s for s in documents.job_pipeline(job,doc) if s[0] not in steps)
        job.stage = key
        doc.state = 'generating'
        job.heartbeat,job.lease_until = now(),now()+180
        model = job.model
        last_error = job.metrics.get('last_error') or {}
        if key.startswith('slide_'):
            minute_key = reserve_call(db,job)
        elif key.startswith('image_'):
            image_provider={'model':cfg.IMAGE_MODEL,'base_url':cfg.IMAGE_BASE_URL.rstrip('/')}
            frozen_provider=job.metrics.get('image_provider')
            if frozen_provider and frozen_provider != image_provider:
                raise ProviderError('image_provider_changed')
            if not frozen_provider:
                job.metrics={**job.metrics,'image_provider':image_provider}
            requests = dict(job.metrics.get('image_requests',{}))
            previous = requests.get(key)
            if not previous:
                # Recheck after text generation; the key/wallet may have changed
                # since checkout. This does not send any billable request.
                remaining=len(tasks)-sum(t['key'] in steps for t in tasks)
                presentations.check_image_capacity(db,remaining,doc.id)
                requests[key] = {'requested_at':now(),'model':cfg.IMAGE_MODEL}
                job.metrics = {**job.metrics,'image_requests':requests}
    count = settings['pages']
    if key.startswith('slide_'):
        index = int(key.split('_')[1])-1
        approved = plan['slides'][index]
        previous_scenes=[]
        for previous_index in range(max(0,index-3),index):
            previous_slide=steps.get(f'slide_{previous_index+1}',{})
            previous_scenes.extend(previous_slide.get('images',{}).values() if native else [previous_slide.get('image_prompt','')])
        call_settings=presentation_call_settings(settings,plan,index,layouts[index] if native else None,previous_scenes)
        if native:
            if last_error.get('stage')==key:
                call_settings['repair_instruction']=({
                    'native_text_budget':'Предыдущий текст был длиннее лимита max_chars. Сделай формулировки короче, сохрани смысл и не пропускай поля.',
                    'native_slot_mismatch':'Верни JSON строго по контракту card: те же ключи content, нужное количество элементов (cards/steps/metrics/items/bullets), все текстовые поля непустые, image — описание сцены для слайдов с картинкой и "" для остальных.',
                    'native_duplicate_image_scene':'Сделай описания изображений разными по смыслу: другое действие, объект или ракурс.',
                }.get(last_error.get('category')) or '')
        started = time.monotonic()
        result, usage = (provider or ai_provider(model=model)).generate(doc.topic,[],key,settings=call_settings)
        with DB.begin() as db:
            job = fenced(db,id,token)
            unused=max(0,CALL_RESERVE-usage)
            job.charged-=unused
            counter(db,minute_key).value-=unused
            job.usage+=usage
            job.metrics={**job.metrics,key:{'tokens':usage,'seconds':round(time.monotonic()-started,3)}}
        if native:
            result=NativeSlideContent.model_validate(result).model_dump()
            try:
                result=native_presentations.prepare_slide_content(result,layouts[index],approved,index,count)
                earlier=[scene for number in range(1,index+1)
                         for scene in (steps.get(f'slide_{number}',{}).get('images') or {}).values()]
                conflict=getattr(native_presentations,'scene_conflict',None)
                if conflict and any(conflict(scene,earlier) for scene in result['images'].values()):
                    raise ValueError('native_duplicate_image_scene')
            except ValueError as exc:
                raise ProviderError('invalid_document_content',True,15,{'category':str(exc)}) from None
        else:
            from .presentation_templates import bullet_capacity
            result = SlideContent.model_validate(result).model_dump()
            result['title'],result['subtitle'] = approved['title'],approved.get('subtitle','')
            if index == 0:
                result['bullets']=[]
            elif not result['bullets'] and not result['lead'] and not result['metrics']:
                # Retry text only, before any billable image requests.
                raise ProviderError('invalid_document_content',True,15,{'category':'slide_bullets'})
            if len(result['bullets'])>bullet_capacity(call_settings['slide_layout']):
                raise ProviderError('invalid_document_content',True,15,{'category':'slide_bullets'})
            presentations.validate_slide_layout(result,index,count,settings)
    elif key.startswith('image_'):
        task=next(t for t in tasks if t['key']==key)
        index=(task['slide_index']+1) if task.get('slide_index') is not None else 1
        path = (cfg.DATA_DIR/'documents'/f'{doc.id}-{key.replace('_','-')}.png').resolve()
        path.parent.mkdir(parents=True,exist_ok=True)
        if previous:
            # Recover a result saved just before a worker crash, never make a second call.
            if not path.exists():
                raise ProviderError('image_result_unknown')
            data=path.read_bytes()
        else:
            try:
                if native:
                    if task.get('slot_id')=='theme':
                        prompt=native_presentations.theme_art_prompt(doc)
                        image_style='vector'
                    else:
                        prompt=steps[f'slide_{index}']['images'][task['slot_id']]
                        image_style=settings.get('image_style','realistic')
                    data=presentations.generate_image(prompt,image_style,size=task['size'],
                                                       aspect_ratio=task.get('aspect_ratio'))
                else:
                    data=presentations.generate_image(steps[f'slide_{index}']['image_prompt'],settings.get('image_style','realistic'))
            except Exception as exc:
                # Provider timeouts can still be billed: leave the persisted request marker.
                if isinstance(exc,ProviderError):
                    if exc.diagnostics.get('http_status') in (401,402,403,429):
                        # Explicit rejection: no image was accepted. This stage may
                        # be resumed after access/quota is fixed, without touching
                        # any completed image checkpoints.
                        with DB.begin() as db:
                            saved_job=fenced(db,id,token)
                            markers=dict(saved_job.metrics.get('image_requests',{}))
                            markers.pop(key,None)
                            saved_job.metrics={**saved_job.metrics,'image_requests':markers}
                    raise ProviderError(exc.code,False,diagnostics=exc.diagnostics) from None
                raise ProviderError('image_result_unknown') from None
            temporary=path.with_suffix('.tmp')
            temporary.write_bytes(data)
            os.replace(temporary,path)
        result={'path':str(path),'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)}
    else:
        content={'slides':[dict(steps[f'slide_{i+1}']) if native else SlideContent.model_validate(steps[f'slide_{i+1}']).model_dump() for i in range(count)]}
        if native:content['layouts']=layouts
        images={} if native else []
        for task in tasks:
            entry=steps[task['key']]
            path=Path(entry['path']).resolve()
            if not path.is_relative_to((cfg.DATA_DIR/'documents').resolve()):
                raise ValueError('image_checkpoint_path')
            data=path.read_bytes()
            if hashlib.sha256(data).hexdigest()!=entry['sha256']:
                raise ValueError('image_checkpoint_hash')
            if native:images[(task['slide_index'],task['slot_id'])]=data
            else:images.append(data)
        if key=='speech':
            script=[]
            for i in range(count):
                step=steps.get(f'slide_{i+1}',{})
                card=(step.get('content') or {}) if native else step
                planned=(doc.approved_plan or {}).get('slides') or []
                title=(card.get('title') or (planned[i].get('title') if i<len(planned) else '') or f'Слайд {i+1}')
                subtitle=card.get('subtitle','') or ''
                notes=(step.get('notes') if native else card.get('notes')) or ''
                script.append({'title':title,'subtitle':subtitle,'notes':notes,
                               'points':speech.slide_points(card)})
            data=speech.build_docx(doc.topic,settings.get('subject',''),script)
            speech.verify_docx(data,script)
            with DB.begin() as db:
                job=fenced(db,id,token)
                saved=db.get(Document,job.document_id)
                documents.store_speech(saved,data,token)
                documents.read_speech(saved)
                result={'sha256':saved.speech_hash,'bytes':len(data)}
        elif key=='validation':
            if len(content['slides'])!=count or len(images)!=len(tasks):
                raise ValueError('slide_count_mismatch')
            result={'checked':True,'slides':count,'images':count}
        elif key=='pptx':
            renderer=native_presentations if native else presentations
            data=renderer.build_pptx(doc,content,images)
            renderer.verify_pptx(data,count)
            with DB.begin() as db:
                job=fenced(db,id,token)
                saved=db.get(Document,job.document_id)
                documents.store(saved,data,token)
                result={'sha256':saved.file_hash,'bytes':len(data)}
        elif key=='pdf':
            if native:
                data=native_presentations.build_pdf_from_pptx(documents.read(doc))
                native_presentations.verify_pdf(data,count)
            else:
                data=presentations.build_pdf(doc,content,images)
                presentations.verify_pdf(data,count)
            folder=cfg.DATA_DIR/'documents'
            target=(folder/f'{doc.id}-{token}.pdf').resolve()
            temporary=target.with_suffix('.tmp')
            temporary.write_bytes(data)
            os.replace(temporary,target)
            with DB.begin() as db:
                job=fenced(db,id,token)
                saved=db.scalar(select(Document).where(Document.id==job.document_id).with_for_update())
                saved.pdf_path,saved.pdf_hash=str(target),hashlib.sha256(data).hexdigest()
                saved.actual_pages=count
                saved.delivery_id,saved.expires=uid(),now()+documents.DELIVERY_TTL
                documents.read(saved)
                documents.read_pdf(saved)
                if saved.settings.get('include_speech'):
                    documents.read_speech(saved)
                order=db.scalar(select(Order).where(Order.id==job.order_id).with_for_update())
                job.steps={k:{'verified':True} for k in job.steps}
                job.steps={**job.steps,'pdf':{'sha256':saved.pdf_hash,'actual_pages':count}}
                job.metrics={k:v for k,v in job.metrics.items() if k not in ('image_requests','native_layouts','native_image_tasks')}
                job.units=[{k:v for k,v in unit.items() if k!='heading'} for unit in job.units]
                job.state,job.stage,job.lease_until,job.error='completed','completed',0,None
                job.heartbeat=now()
                saved.state='completed'
                saved.plan=saved.approved_plan=None
                prefix='simulated_' if order.receipt_status=='simulated_no_charge' else ''
                order.state=(prefix+'refund' if prefix and order.refunded==order.amount else
                             prefix+'partial_refund' if prefix and order.refunded else
                             'refunded' if order.refunded==order.amount else
                             'partially_refunded' if order.refunded else 'completed')
                if order.method=='bonus':
                    bonus.change(db,order.user_id,'capture:'+order.id,'capture',order.amount,order.id)
                else:
                    bonus.cashback(db,order)
                    bonus.qualify(db,order)
            # Saved PPTX and PDF own the images now; remove temporary image checkpoints.
            for task in tasks:
                (folder/f'{doc.id}-{task["key"].replace("_","-")}.png').unlink(missing_ok=True)
            return
        else:
            raise ProviderError('checkpoint_inconsistent')
    with DB.begin() as db:
        job=fenced(db,id,token)
        job.steps={**job.steps,key:result}
        job.state,job.error,job.attempts='queued',None,0
        job.retry_at,job.lease_until,job.heartbeat=0,0,now()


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
