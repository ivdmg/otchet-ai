import base64
import io
from types import SimpleNamespace
import httpx
import pytest
from PIL import Image
from pptx import Presentation
from pypdf import PdfReader
from app.prototype import presentations as p
from app.prototype.config import cfg
from app.prototype.providers import ProviderError


def image_bytes():
    out=io.BytesIO(); Image.new('RGB',(800,600),(34,145,131)).save(out,'PNG');return out.getvalue()


def content():
    return {'slides':[{'title': 'Современные технологии очистки воды' if i==0 else f'Этап {i}: очистка и контроль',
                      'subtitle':'От исходной воды к безопасному использованию',
                      'bullets':[] if i==0 else ['Механические фильтры задерживают крупные примеси.',
                                                 'Выбор технологии зависит от состава воды.',
                                                 'Контроль качества сопровождает каждый этап.'],
                      'notes':'Объясните, как эта стадия связана с предыдущей.'} for i in range(10)]}


def test_editable_pptx_and_pdf_have_ten_slides_with_images(tmp_path):
    doc=SimpleNamespace(topic='Современные технологии очистки воды',settings={'pages':10})
    data=content(); images=[image_bytes()]*10
    pptx=p.build_pptx(doc,data,images);pdf=p.build_pdf(doc,data,images)
    p.verify_pptx(pptx,10);p.verify_pdf(pdf,10)
    slides=Presentation(io.BytesIO(pptx)).slides
    assert 'Современные технологии' in ' '.join(' '.join(s.text for s in slides[0].shapes if s.has_text_frame).split())
    assert not slides[1].has_notes_slide or not slides[1].notes_slide.notes_text_frame.text.strip()
    assert 'Механические' in PdfReader(io.BytesIO(pdf)).pages[1].extract_text()
    # Artifacts for local visual inspection only; no provider call.
    from pathlib import Path
    folder=Path('.local/presentation-review');folder.mkdir(exist_ok=True)
    (folder/'mock.pptx').write_bytes(pptx);(folder/'mock.pdf').write_bytes(pdf)


def test_missing_image_rejected():
    doc=SimpleNamespace(topic='Тема',settings={'pages':10})
    with pytest.raises(ValueError,match='count'):
        p.build_pptx(doc,content(),[image_bytes()]*9)


def test_image_request_one_post_no_key_leak(monkeypatch):
    monkeypatch.setattr(cfg,'IMAGE_API_KEY','unit-test-image-key')
    calls=[]
    def respond(request):
        calls.append(request)
        assert request.headers['authorization']=='Bearer unit-test-image-key'
        return httpx.Response(200,json={'data':[{'b64_json':base64.b64encode(image_bytes()).decode()}]})
    result=p.generate_image('Solar panels in a green field','graphic',transport=httpx.MockTransport(respond))
    assert len(calls)==1 and result[:2]==b'\xff\xd8'
    assert b'graphic illustration' in calls[0].content


def test_image_timeout_never_retried(monkeypatch):
    monkeypatch.setattr(cfg,'IMAGE_API_KEY','unit-test-image-key');calls=[]
    def respond(request):
        calls.append(request);raise httpx.ReadTimeout('unknown billing')
    with pytest.raises(ProviderError,match='image_request_uncertain'):
        p.generate_image('Solar panels in a green field',transport=httpx.MockTransport(respond))
    assert len(calls)==1


@pytest.mark.parametrize('url',['http://example.com/a.png','https://127.0.0.1/a.png','https://user:pass@example.com/a.png'])
def test_private_image_download_rejected(url):
    with pytest.raises(ProviderError):p._public_url(url)


def quota_transport(available=50000,wallet=50000,unlimited=False,broken=False):
    def respond(request):
        assert request.method=='GET'  # Quota checks must never generate images.
        if broken:
            return httpx.Response(503)
        if request.url.path=='/api/usage/token/':
            assert request.headers['authorization']=='Bearer unit-quota-key'
            return httpx.Response(200,json={'data':{'expires_at':-1,'model_limits_enabled':True,
                'model_limits':{'anymedia/fibo-lite':True},'unlimited_quota':unlimited,
                'total_available':available,'user_quota':{'total_available':wallet}}})
        assert 'authorization' not in request.headers
        if request.url.path=='/api/status':
            return httpx.Response(200,json={'data':{'quota_per_unit':500000}})
        if request.url.path=='/api/pricing':
            return httpx.Response(200,json={'data':[{'model_name':'anymedia/fibo-lite','quota_type':1,
                'model_price':0.00816,'enable_groups':['default']}],'group_ratio':{'default':1}})
        raise AssertionError(str(request.url))
    return httpx.MockTransport(respond)


@pytest.mark.parametrize('available,wallet,unlimited,expected',[
    (50000,50000,False,None),(2516,502515,False,'image_credits_required'),
    (50000,100,False,'image_credits_required'),(0,50000,True,None),
    (0,100,True,'image_credits_required'),
])
def test_quota_and_wallet_admission(monkeypatch,available,wallet,unlimited,expected):
    monkeypatch.setattr(cfg,'IMAGE_API_KEY','unit-quota-key')
    monkeypatch.setattr(cfg,'IMAGE_MODEL','anymedia/fibo-lite')
    monkeypatch.setattr(cfg,'IMAGE_BASE_URL','https://neiropoint.ru/v1')
    transport=quota_transport(available,wallet,unlimited)
    if expected:
        with pytest.raises(ProviderError) as error:p.image_capacity(10,transport=transport)
        assert error.value.code==expected
    else:
        assert p.image_capacity(10,transport=transport)['required_units']==48960


def test_quota_outage_does_not_allow_paid_generation(monkeypatch):
    monkeypatch.setattr(cfg,'IMAGE_API_KEY','unit-quota-key')
    with pytest.raises(ProviderError) as error:p.image_capacity(10,transport=quota_transport(broken=True))
    assert error.value.code=='image_preflight_unavailable'
