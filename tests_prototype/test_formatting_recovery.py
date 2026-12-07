"""Regression for a live PDF failure: short TOC leaders and file lifetime on retry."""
import hashlib
import pytest
from sqlalchemy import select
from app.prototype import documents
from app.prototype.models import DB,Document,Job,now
from app.prototype.config import cfg
from app.prototype.worker import run_one
from .test_layout import fixture_document
from .test_recovery import paid,body
from .helpers import TestAI


@pytest.mark.parametrize('leader',['','.', '..','........'])
def test_toc_accepts_any_length_of_tab_leader(leader):
    assert documents.pdf_paragraph_matches('1.2 Long heading\t6','GostContents','1.2Longheading'+leader+'6Next')
    assert not documents.pdf_paragraph_matches('1.2 Long heading\t9','GostContents','1.2Longheading'+leader+'6Next')
    assert not documents.pdf_paragraph_matches('1.2 Long heading6','Normal','1.2Longheading.6Next')


def test_failed_conversion_does_not_change_source_file(monkeypatch):
    from pathlib import Path
    d,units,steps=fixture_document(7);d.file_bytes=None
    documents.store(d,documents.build(d,steps,units),'conversion-failure')
    original=Path(d.file_path).read_bytes();original_path=d.file_path;original_hash=d.file_hash
    def reject(trial):
        Path(trial.file_path).write_bytes(b'explicit failed converter output')
        raise ValueError('pdf_content_mismatch')
    monkeypatch.setattr(documents,'_convert_pdf',reject)
    with pytest.raises(ValueError,match='pdf_content_mismatch'): documents.convert_pdf(d)
    assert d.file_path==original_path and d.file_hash==original_hash
    assert Path(d.file_path).read_bytes()==original
    assert hashlib.sha256(documents.read(d)).hexdigest()==original_hash


def test_pdf_retry_preserves_file_lifetime_and_never_calls_ai(client,monkeypatch):
    did=paid(client,monkeypatch)
    for _ in range(20):
        with DB() as db:
            j=body(db,did)
            if 'docx' in j.steps: break
        assert run_one(TestAI())
    with DB.begin() as db:
        j=body(db,did);d=db.get(Document,did)
        assert 'docx' in j.steps and 'pdf' not in j.steps
        j.state=d.state='paused';j.stage='pdf';j.error='worker_internal_error'
        from app.prototype.models import Order
        db.get(Order,j.order_id).state='paused'
    assert client.post(f'/api/v1/documents/{did}/retry').status_code==202
    with DB() as db: assert db.get(Document,did).expires>now()
    class NoAI:
        def generate(self,*args,**kwargs): raise AssertionError('Formatting must not call AI')
    assert run_one(NoAI())
    d=client.get(f'/api/v1/documents/{did}').json()
    assert d['state']=='completed' and d['actual_pages']==7 and d['delivery_id']
    assert client.get('/api/v1/referrals').json()['available']==995


def test_pdf_body_keeps_body_digits_and_ignores_footer_across_pages():
    from types import SimpleNamespace

    class Page:
        mediabox = SimpleNamespace(bottom=0)
        def __init__(self, chunks):
            self.chunks = chunks
        def extract_text(self, visitor_text):
            for text,y in self.chunks:
                visitor_text(text,(1,0,0,1,0,0),(1,0,0,1,0,y),None,14)

    pages = [Page([('4\n',31),('Первый фрагмент ',100)]),
             Page([('5\n',31),('абзаца, затем ',740),('5',720),(' примеров.',700)])]
    extracted = ''.join(documents.pdf_body_text(page,number) for number,page in enumerate(pages,4))
    assert extracted == 'Первый фрагмент абзаца, затем 5 примеров.'
