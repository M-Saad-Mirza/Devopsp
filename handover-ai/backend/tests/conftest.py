"""Isolated HTTP test DB. TEST_DATABASE_URL must name a disposable test/qa DB; tables are dropped."""
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
from urllib.parse import urlparse
import pytest

_test_root=tempfile.TemporaryDirectory(prefix='handover-api-test-')
_test_url=os.environ.get('TEST_DATABASE_URL')
if _test_url and not any(x in urlparse(_test_url).path.lower() for x in ('test','qa')):
    raise RuntimeError('TEST_DATABASE_URL must name a disposable test or qa database. Tests drop its schema.')
os.environ['DATABASE_URL']=_test_url or f'sqlite:///{_test_root.name}/test.db'
os.environ['SECRET_KEY']='only-for-isolated-tests-'+'0'*40
os.environ['DATA_DIR']=str(Path(_test_root.name)/'data')

from fastapi.testclient import TestClient
from app.main import app
from app.database import Base,engine,SessionLocal
from app import models as m,common
from app.routers import meetings,knowledge
from app.security import hash_password,create_access_token,_login_attempts


class FakeAI:
    """Test-only adapter. Never imported into the deployed application."""
    def __init__(self):self.sources=[];self.history=[];self.fail=False
    def health(self):return {'ollama':'test','model':'test','embeddings':'test','whisper':'test'}
    def index_source(self,source):
        from app.services.ai import AIError
        if self.fail:raise AIError('Test AI is offline.')
    def answer(self,question,sources,history):
        from app.services.ai import AIError
        if self.fail:raise AIError('Test AI is offline.')
        self.sources,self.history=sources,history
        citations=[]
        if sources:
            src=sources[0];section=src['sections'][0]
            citations=[{k:src[k] for k in ['source_type','source_id','revision','title']}|{'locator':section['locator'],'excerpt':section['text'][:300]}]
        return {'answer':'Test response using approved sources only.','citations':citations}
    def summarize(self,sources):return {'content':'Test summary.','citations':[]}
    def transcribe(self,path):return '[00:00:00 – 00:00:05] Sara will test the release on Friday.'
    def extract_items(self,transcript):return [{'kind':'task','text':'Test release','owner':'Sara','due_date':'Friday'}]


@pytest.fixture
def api(monkeypatch):
    Base.metadata.drop_all(engine);Base.metadata.create_all(engine);_login_attempts.clear()
    fake=FakeAI()
    for module in [common,meetings,knowledge]:monkeypatch.setattr(module,'get_ai',lambda:fake)
    password='TestPassword!2026';hashed=hash_password(password)
    with SessionLocal() as db:
        c1,c2=m.Company(name='First Company'),m.Company(name='Second Company');db.add_all([c1,c2]);db.flush()
        users={}
        for key,role,company in [('admin','admin',c1),('pm','pm',c1),('employee','employee',c1),('peer','employee',c1),('unassigned','employee',c1),('outsider','admin',c2)]:
            user=m.User(company_id=company.id,username=key,full_name=key.title(),password_hash=hashed,role=role)
            db.add(user);db.flush();users[key]=user
        p=m.Project(company_id=c1.id,code='ONE',name='First Project',created_by=users['pm'].id)
        q=m.Project(company_id=c2.id,code='ONE',name='Second Project',created_by=users['outsider'].id)
        db.add_all([p,q]);db.flush()
        for key in ['pm','employee','peer']:db.add(m.ProjectMember(project_id=p.id,user_id=users[key].id))
        db.commit();tokens={key:create_access_token(user) for key,user in users.items()};ids={key:user.id for key,user in users.items()}
        project_id,foreign_id=p.id,q.id
    with TestClient(app) as client:
        def call(method,path,as_user='employee',**kwargs):
            headers=kwargs.pop('headers',{})
            if as_user:headers['Authorization']='Bearer '+tokens[as_user]
            return client.request(method,'/api'+path,headers=headers,**kwargs)
        yield SimpleNamespace(client=client,call=call,fake=fake,ids=ids,tokens=tokens,project_id=project_id,foreign_id=foreign_id,password=password)
    Base.metadata.drop_all(engine)


@pytest.fixture
def uploaded(api):
    result=api.call('POST',f'/projects/{api.project_id}/documents',files={'file':('Brief.txt',b'Original release is Friday.','text/plain')})
    assert result.status_code==201,result.text
    return result.json()
