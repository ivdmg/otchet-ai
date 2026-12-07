from typing import Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select, true
from sqlalchemy.dialects.postgresql import insert

from .auth import current_user, get_db
from .config import cfg
from .models import Counter, DB, Document, Job, Order, PaymentEvent, User, now

router = APIRouter(prefix='/api/v1/admin')


PERIODS = {'hour': (300, 12), 'day': (3600, 24), 'week': (86400, 7), 'month': (86400, 30)}
PAGE_SIZE = 10


def record_request(status):
    clock = now()
    group = status // 100
    keys = (f'http:{clock//3600}:{group}xx', f'http-5m:{clock//300}:{group}xx')
    with DB.begin() as db:
        db.execute(insert(Counter).values([{'key': key, 'value': 1} for key in keys]).on_conflict_do_update(
            index_elements=[Counter.key], set_={'value': Counter.value + 1}))


def require_admin(user=Depends(current_user)):
    if not user.is_admin:
        raise HTTPException(403, 'admin_required')
    return user


@router.get('/traffic')
def traffic(period: Literal['hour','day','week','month']='day',
            user=Depends(require_admin), db=Depends(get_db)):
    interval, count = PERIODS[period]
    latest = now() // interval
    first = latest - count + 1
    points = {i: {'time': i*interval, 'requests': 0, 'errors': 0} for i in range(first, latest+1)}
    source_interval = 300 if period == 'hour' else 3600
    source_prefix = 'http-5m' if period == 'hour' else 'http'
    ratio = interval // source_interval
    # Counter keys are fixed-width epoch buckets within the supported window.
    lower = f'{source_prefix}:{first*ratio}:'
    upper = f'{source_prefix}:{(latest+1)*ratio}:'
    for key,value in db.execute(select(Counter.key,Counter.value).where(Counter.key>=lower, Counter.key<upper)):
        _, bucket, status = key.split(':')
        point = points[int(bucket)//ratio]
        point['requests'] += value
        if status == '5xx':
            point['errors'] += value
    return {'points': list(points.values())}


@router.get('/accounts')
def accounts(page: int=Query(default=1,ge=1), user=Depends(require_admin), db=Depends(get_db)):
    total = db.scalar(select(func.count()).select_from(User))
    pages = max(1, (total+PAGE_SIZE-1)//PAGE_SIZE)
    page = min(page,pages)
    recent = (select(User.id,User.email,User.created,User.verified,User.is_admin)
              .order_by(User.created.desc(),User.id).offset((page-1)*PAGE_SIZE).limit(PAGE_SIZE).subquery())
    docs = select(func.count(),func.max(Document.created)).where(Document.user_id==recent.c.id).lateral()
    orders = select(func.count()).where(Order.user_id==recent.c.id).correlate(recent).scalar_subquery()
    rows = db.execute(select(recent.c.email,recent.c.created,recent.c.verified,recent.c.is_admin,
                             *docs.c,orders).select_from(recent.join(docs,true()))
                      .order_by(recent.c.created.desc(),recent.c.id)).all()
    return {'page': page, 'pages': pages, 'total': total,
            'items': [{'email': email, 'created': created, 'verified': verified, 'admin': admin,
                       'documents': count, 'last_document': latest, 'orders': order_count}
                      for email,created,verified,admin,count,latest,order_count in rows]}


def provider_key_usage():
    if cfg.APP_ENV == 'test' or cfg.AI_PROVIDER != 'openrouter' or not cfg.OPENROUTER_API_KEY:
        return None, None
    try:
        response = httpx.get('https://openrouter.ai/api/v1/key',
                             headers={'Authorization':'Bearer '+cfg.OPENROUTER_API_KEY}, timeout=3)
        response.raise_for_status()
        data = response.json()['data']
        return tuple(value if type(value) in (float,int) else None
                     for value in (data.get('usage'),data.get('limit_remaining')))
    except (httpx.HTTPError,ValueError,TypeError,KeyError,AttributeError):
        return None, None


@router.get('/overview')
def overview(user=Depends(require_admin), db=Depends(get_db)):
    clock = now()
    usage = {model: [tokens,count] for model,tokens,count in
             db.execute(select(Job.model, func.sum(Job.usage), func.count()).group_by(Job.model))}
    for key,value in db.execute(select(Counter.key, Counter.value).where(Counter.key.like('guest-history:%'))):
        _, metric, model = key.split(':',2)
        usage.setdefault(model,[0,0])[0 if metric=='tokens' else 1] += value
    jobs = dict(db.execute(select(Job.state, func.count()).where(Job.kind=='document')
                           .group_by(Job.state)).all())
    recent_completed = (Job.kind=='document', Job.state=='completed', Job.heartbeat>=clock-86400)
    p95 = db.scalar(select(func.percentile_cont(0.95).within_group(Job.heartbeat-Job.created))
                    .where(*recent_completed))
    failures = db.execute(select(Job.error, func.count()).where(
        Job.kind=='document', Job.state.in_(['failed','paused']), Job.heartbeat>=clock-86400,
        Job.error.is_not(None)).group_by(Job.error).order_by(func.count().desc()).limit(5)).all()
    oldest = db.scalar(select(func.min(Job.created)).where(Job.state.in_(['queued','retry'])))
    active = ['queued','running','retry']
    paid = select(PaymentEvent.order_id).where(PaymentEvent.id.like('%:succeeded'))
    revenue = db.scalar(select(func.coalesce(func.sum(Order.amount-Order.refunded),0))
                        .where(Order.payment_id.is_not(None), Order.id.in_(paid)))
    spent = db.get(Counter, f'execution:{clock//86400}')
    admission = db.get(Counter, f'admission:{clock//86400}')
    spend, remaining = provider_key_usage()
    return {
        'users': db.scalar(select(func.count()).select_from(User)),
        'active_users_24h': db.scalar(select(func.count(func.distinct(Document.user_id)))
                                      .where(Document.created>=clock-86400)),
        'orders': db.scalar(select(func.count()).select_from(Order)),
        'verified_test_revenue_kopecks': revenue,
        'simulated_orders': db.scalar(select(func.count()).select_from(Order)
                                      .where(Order.receipt_status=='simulated_no_charge')),
        'reported_tokens': sum(tokens for tokens,_ in usage.values()),
        'models': [{'model': model, 'tokens': tokens, 'jobs': count} for model,(tokens,count) in usage.items()],
        'daily_tokens': cfg.DAILY_TOKENS,
        'reserved_execution_tokens': spent.value if spent else 0,
        'reserved_admission_tokens': admission.value if admission else 0,
        'provider_spend_usd': spend,
        'provider_key_remaining_usd': remaining,
        'jobs': jobs,
        'completed_p95_seconds': round(p95) if p95 is not None else None,
        'recent_failures': [{'reason': reason, 'count': count} for reason,count in failures],
        'queue_depth': db.scalar(select(func.count()).select_from(Job).where(Job.state.in_(active))),
        'oldest_queue_seconds': clock-oldest if oldest is not None else 0,
    }
