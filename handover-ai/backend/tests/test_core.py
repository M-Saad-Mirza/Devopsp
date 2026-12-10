from sqlalchemy import select
from app import models as m
from app.database import SessionLocal


def request_update(api,doc):
    return api.call('POST',f"/documents/{doc['id']}/requests",data={'kind':'update','reason':'Correct release date','base_version':str(doc['current_version'])},files={'file':('New.txt',b'Updated release is Monday.','text/plain')})


def review(api,rid,decision='approve',note='Reviewed the source'):
    return api.call('POST',f'/requests/{rid}/review',as_user='pm',json={'decision':decision,'note':note})


def ask(api):
    c=api.call('POST',f'/projects/{api.project_id}/chats',json={}).json()
    return api.call('POST',f"/chats/{c['id']}/messages",json={'content':'When is the release?'})


def test_employee_upload_needs_no_approval(api,uploaded):
    assert uploaded['current_version']==1 and uploaded['pending_request_id'] is None
    assert api.call('GET','/requests').json()==[]
    r=api.call('GET',f"/documents/{uploaded['id']}/versions/1/preview")
    assert r.status_code==200 and r.json()['sections'][0]['text']=='Original release is Friday.'
    assert ask(api).status_code==201 and api.fake.sources[0]['revision']==1


def test_pending_update_is_invisible_to_rag_until_pm_approves(api,uploaded):
    req=request_update(api,uploaded);assert req.status_code==201,req.text
    rid=req.json()['id'];assert req.json()['status']=='pending'
    assert api.call('GET',f"/documents/{uploaded['id']}").json()['current_version']==1
    assert ask(api).status_code==201 and api.fake.sources[0]['sections'][0]['text']=='Original release is Friday.'
    assert api.call('GET',f'/requests/{rid}/preview',as_user='pm').json()['sections'][0]['text']=='Updated release is Monday.'
    r=review(api,rid);assert r.status_code==200,r.text
    assert r.json()['status']=='approved'
    after=api.call('GET',f"/documents/{uploaded['id']}").json()
    assert after['current_version']==2 and len(after['versions'])==2
    assert ask(api).status_code==201 and api.fake.sources[0]['revision']==2
    assert api.fake.sources[0]['sections'][0]['text']=='Updated release is Monday.'
    assert review(api,rid).status_code==409


def test_reject_preserves_original_and_requires_reason(api,uploaded):
    rid=request_update(api,uploaded).json()['id']
    assert review(api,rid,'reject','').status_code==422
    assert review(api,rid,'reject','Original date is correct.').json()['status']=='rejected'
    assert api.call('GET',f"/documents/{uploaded['id']}").json()['current_version']==1
    assert request_update(api,uploaded).status_code==201


def test_duplicate_pending_and_cancellation(api,uploaded):
    rid=request_update(api,uploaded).json()['id']
    assert request_update(api,uploaded).status_code==409
    assert api.call('POST',f'/requests/{rid}/cancel',as_user='peer').status_code==404
    assert api.call('POST',f'/requests/{rid}/cancel').json()['status']=='cancelled'
    assert api.call('POST',f'/requests/{rid}/cancel').status_code==409
    assert request_update(api,uploaded).status_code==201


def test_employee_cannot_bypass_approval_or_change_peer_document(api,uploaded):
    did=uploaded['id']
    assert api.call('POST',f'/documents/{did}/replace',data={'reason':'Try bypass','base_version':'1'},files={'file':('Bad.txt',b'Bypass','text/plain')}).status_code==403
    assert api.call('POST',f'/documents/{did}/requests',as_user='peer',data={'kind':'delete','reason':'Different owner','base_version':'1'}).status_code==403
    assert api.call('DELETE',f'/documents/{did}').status_code==405
    assert api.call('GET',f'/documents/{did}').json()['current_version']==1


def test_delete_after_approval_removes_all_preview_and_rag_access(api,uploaded):
    did=uploaded['id']
    req=api.call('POST',f'/documents/{did}/requests',data={'kind':'delete','reason':'Outdated information','base_version':'1'})
    assert req.status_code==201
    assert len(api.call('GET',f'/projects/{api.project_id}/documents').json())==1
    assert review(api,req.json()['id']).status_code==200
    assert api.call('GET',f'/projects/{api.project_id}/documents').json()==[]
    for role in ['admin','pm','employee']:assert api.call('GET',f'/documents/{did}/versions/1/preview',as_user=role).status_code==404
    assert ask(api).status_code==201 and api.fake.sources==[]
    with SessionLocal() as db:
        assert db.get(m.Document,did).is_deleted
        assert db.scalar(select(m.DocumentVersion).where(m.DocumentVersion.document_id==did)) is not None


def test_pm_update_invalidates_stale_request_and_second_write(api,uploaded):
    rid=request_update(api,uploaded).json()['id'];did=uploaded['id']
    def replace():return api.call('POST',f'/documents/{did}/replace',as_user='pm',data={'reason':'PM correction','base_version':'1'},files={'file':('PM.txt',b'PM date is Tuesday.','text/plain')})
    r=replace();assert r.status_code==200,r.text
    assert r.json()['current_version']==2
    assert api.call('GET','/requests').json()[0]['status']=='stale'
    assert review(api,rid).status_code==409
    assert request_update(api,uploaded).status_code==409
    assert replace().status_code==409


def test_admin_is_not_content_editor_or_approver(api,uploaded):
    rid=request_update(api,uploaded).json()['id']
    assert api.call('POST',f'/projects/{api.project_id}/documents',as_user='admin',files={'file':('Admin.txt',b'Admin edit','text/plain')}).status_code==403
    assert api.call('POST',f'/requests/{rid}/review',as_user='admin',json={'decision':'approve','note':''}).status_code==403
    assert api.call('POST',f'/projects/{api.project_id}/summaries',as_user='admin',json={'title':'Not allowed','content':'Notes'}).status_code==403
    assert api.call('GET',f'/projects/{api.project_id}/documents',as_user='admin').status_code==200


def test_company_and_project_isolation(api,uploaded):
    for role in ['outsider','unassigned']:
        assert api.call('GET',f'/projects/{api.project_id}/documents',as_user=role).status_code==404
        assert api.call('GET',f"/documents/{uploaded['id']}/versions/1/preview",as_user=role).status_code==404
    assert len(api.call('GET','/projects',as_user='outsider').json())==1
    assert api.call('POST',f'/projects/{api.project_id}/members',as_user='pm',json={'user_id':api.ids['outsider']}).status_code==404
    assert api.call('PATCH',f"/users/{api.ids['outsider']}",as_user='admin',json={'is_active':False}).status_code==404
    assert api.call('GET','/users').status_code==403
    assert api.call('GET','/users/directory').status_code==403


def test_membership_revocation_applies_to_existing_token_and_chat(api,uploaded):
    c=api.call('POST',f'/projects/{api.project_id}/chats',json={}).json()
    assert api.call('DELETE',f"/projects/{api.project_id}/members/{api.ids['employee']}",as_user='pm').status_code==200
    assert api.call('GET',f"/documents/{uploaded['id']}").status_code==404
    assert api.call('GET',f"/chats/{c['id']}").status_code==404
    assert api.call('GET','/notifications').json()==[]


def test_login_live_deactivation_and_password_revocation(api):
    assert api.call('GET','/auth/me',as_user=None).status_code==401
    assert api.call('POST','/auth/login',as_user=None,json={'username':'employee','password':'WrongPass!'}).status_code==401
    r=api.call('POST','/auth/login',as_user=None,json={'username':'EMPLOYEE','password':api.password})
    assert r.status_code==200 and r.json()['user']['role']=='employee'
    assert api.call('POST','/auth/password',json={'current_password':'wrong','new_password':'NewPassword!2026'}).status_code==400
    assert api.call('POST','/auth/password',json={'current_password':api.password,'new_password':'NewPassword!2026'}).status_code==200
    assert api.call('GET','/auth/me').status_code==401
    assert api.call('POST','/auth/login',as_user=None,json={'username':'employee','password':'NewPassword!2026'}).status_code==200
    assert api.call('PATCH',f"/users/{api.ids['employee']}",as_user='admin',json={'is_active':False}).status_code==200
    assert api.call('POST','/auth/login',as_user=None,json={'username':'employee','password':'NewPassword!2026'}).status_code==401


def test_admin_self_protection_and_user_project_creation(api):
    for changes in [{'is_active':False},{'role':'employee'}]:assert api.call('PATCH',f"/users/{api.ids['admin']}",as_user='admin',json=changes).status_code==400
    r=api.call('POST','/users',as_user='admin',json={'username':'new.pm','full_name':'New PM','role':'pm','password':'FreshPassword!2026'})
    assert r.status_code==201 and 'password_hash' not in r.json()
    assert api.call('POST','/projects',json={'code':'BAD','name':'Forbidden'}).status_code==403
    p=api.call('POST','/projects',as_user='pm',json={'code':'NEW','name':'Another project'}).json()
    assert api.call('GET',f"/projects/{p['id']}/members",as_user='pm').json()[0]['id']==api.ids['pm']
    assert api.call('DELETE',f"/projects/{api.project_id}/members/{api.ids['pm']}",as_user='admin').status_code==409


def test_file_validation_filename_sanitization_and_duplicates(api,uploaded):
    for name,data in [('run.exe',b'No execution'),('empty.txt',b''),('bad.pdf',b'Not a PDF')]:
        assert api.call('POST',f'/projects/{api.project_id}/documents',files={'file':(name,data,'application/octet-stream')}).status_code==400
    assert api.call('POST',f'/projects/{api.project_id}/documents',files={'file':('Brief.txt',b'duplicate','text/plain')}).status_code==409
    r=api.call('POST',f'/projects/{api.project_id}/documents',files={'file':('../safe.txt',b'Safe name','text/plain')})
    assert r.status_code==201 and r.json()['name']=='safe.txt'


def test_ai_failure_keeps_upload_and_does_not_save_partial_chat(api):
    api.fake.fail=True
    r=api.call('POST',f'/projects/{api.project_id}/documents',files={'file':('offline.txt',b'Important text','text/plain')})
    assert r.status_code==201
    did=r.json()['id'];detail=api.call('GET',f'/documents/{did}').json()
    assert detail['index_status']=='failed' and 'offline' in detail['index_error']
    c=api.call('POST',f'/projects/{api.project_id}/chats',json={}).json();cid=c['id']
    assert api.call('POST',f'/chats/{cid}/messages',json={'content':'What matters?'}).status_code==503
    assert api.call('GET',f'/chats/{cid}').json()['messages']==[]
    api.fake.fail=False
    assert api.call('POST',f'/documents/{did}/reindex',as_user='pm').status_code==200
    assert api.call('GET',f'/documents/{did}').json()['index_status']=='ready'


def test_chat_history_private_and_followups_persist(api,uploaded):
    c=api.call('POST',f'/projects/{api.project_id}/chats',json={}).json();path=f"/chats/{c['id']}"
    for content in ['Who owns the release?','When is it due?']:assert api.call('POST',path+'/messages',json={'content':content}).status_code==201
    assert len(api.fake.history)==2 and len(api.call('GET',path).json()['messages'])==4
    assert api.call('GET',path,as_user='peer').status_code==404
    assert api.call('GET',path,as_user='admin').status_code==404
    assert api.call('DELETE',path).status_code==200 and api.call('GET',path).status_code==404


def test_meeting_requires_pm_review_and_only_approved_enters_rag(api):
    r=api.call('POST',f'/projects/{api.project_id}/meetings',data={'title':'Release planning'},files={'file':('meeting.wav',b'fake-audio-for-test-adapter','audio/wav')})
    assert r.status_code==201;mid=r.json()['id']
    assert api.call('GET',f'/meetings/{mid}',as_user='peer').status_code==404
    assert api.call('POST',f'/meetings/{mid}/process').status_code==202
    assert api.call('GET',f'/meetings/{mid}').json()['status']=='draft'
    assert ask(api).status_code==201 and api.fake.sources==[]
    assert api.call('POST',f'/meetings/{mid}/approve').status_code==403
    assert api.call('PATCH',f'/meetings/{mid}',as_user='pm',json={'transcript':'[00:00:00 – 00:00:05] Sara will test on Friday.','items':[{'kind':'task','text':'Test release','owner':'Sara','due_date':'Friday'}]}).status_code==200
    assert api.call('POST',f'/meetings/{mid}/approve',as_user='pm').status_code==200
    assert api.call('GET',f'/meetings/{mid}',as_user='peer').status_code==200
    assert ask(api).status_code==201 and api.fake.sources[0]['source_type']=='meeting'
    assert api.call('PATCH',f'/meetings/{mid}',as_user='pm',json={'title':'Changed later'}).status_code==409
    assert api.call('POST',f'/meetings/{mid}/approve',as_user='pm').status_code==409


def test_summary_drafts_hidden_until_published(api):
    r=api.call('POST',f'/projects/{api.project_id}/summaries',as_user='pm',json={'title':'Draft handover','content':'Review before publishing.'})
    assert r.status_code==201;sid=r.json()['id']
    assert api.call('GET',f'/projects/{api.project_id}/summaries').json()==[]
    assert api.call('PATCH',f'/summaries/{sid}',json={'status':'published'}).status_code==403
    assert api.call('PATCH',f'/summaries/{sid}',as_user='pm',json={'status':'published'}).status_code==200
    assert api.call('GET',f'/projects/{api.project_id}/summaries').json()[0]['id']==sid
    assert len(api.call('GET','/notifications').json())==1


def test_notification_ownership_and_company_scoped_audit(api,uploaded):
    rid=request_update(api,uploaded).json()['id'];notes=api.call('GET','/notifications',as_user='pm').json()
    assert len(notes)==1 and notes[0]['request_id']==rid
    assert api.call('POST',f"/notifications/{notes[0]['id']}/read").status_code==404
    assert api.call('POST','/notifications/read-all',as_user='pm').status_code==200
    assert api.call('GET','/notifications',as_user='pm').json()[0]['is_read']
    assert api.call('GET','/activity',as_user='outsider').json()==[]
    assert api.call('GET','/dashboard').json()['pending_requests']==1


def test_archived_projects_read_only(api,uploaded):
    assert api.call('PATCH',f'/projects/{api.project_id}',as_user='pm',json={'status':'archived'}).status_code==200
    assert api.call('GET',f'/projects/{api.project_id}/documents').status_code==200
    assert api.call('POST',f'/projects/{api.project_id}/documents',files={'file':('Other.txt',b'No change','text/plain')}).status_code==409
    assert request_update(api,uploaded).status_code==409
    assert api.call('PATCH',f'/projects/{api.project_id}',as_user='pm',json={'status':'active'}).status_code==200
    assert request_update(api,uploaded).status_code==201


def test_removed_requester_cannot_get_request_approved(api,uploaded):
    rid=request_update(api,uploaded).json()['id']
    assert api.call('DELETE',f"/projects/{api.project_id}/members/{api.ids['employee']}",as_user='pm').status_code==200
    assert review(api,rid).status_code==409
    assert review(api,rid,'reject','Requester left.').status_code==200


def test_ai_summary_rechecks_archival_after_generation(api,uploaded,monkeypatch):
    def archive_while_generating(sources):
        with SessionLocal() as db:
            db.get(m.Project,api.project_id).status='archived';db.commit()
        return {'content':'A summary that must not be saved.','citations':[]}
    monkeypatch.setattr(api.fake,'summarize',archive_while_generating)
    r=api.call('POST',f'/projects/{api.project_id}/summaries/generate',as_user='pm',json={'title':'Interrupted handover'})
    assert r.status_code==409
    assert api.call('GET',f'/projects/{api.project_id}/summaries',as_user='pm').json()==[]


def test_ai_chat_rechecks_source_revision_after_generation(api,uploaded,monkeypatch):
    def change_while_generating(question,sources,history):
        with SessionLocal() as db:
            doc=db.get(m.Document,uploaded['id']);doc.is_deleted=True;db.commit()
        return {'answer':'Old knowledge must not be saved.','citations':[]}
    monkeypatch.setattr(api.fake,'answer',change_while_generating)
    assert ask(api).status_code==409


def test_ai_rechecks_password_revocation_after_generation(api,uploaded,monkeypatch):
    def revoke_while_generating(question,sources,history):
        with SessionLocal() as db:
            db.get(m.User,api.ids['employee']).token_version+=1;db.commit()
        return {'answer':'Must not be saved after revocation.','citations':[]}
    monkeypatch.setattr(api.fake,'answer',revoke_while_generating)
    assert ask(api).status_code==401


def test_only_pm_cannot_be_demoted_until_replacement_assigned(api):
    for changes in [{'role':'employee'},{'is_active':False}]:
        assert api.call('PATCH',f"/users/{api.ids['pm']}",as_user='admin',json=changes).status_code==409


def test_simultaneous_approvals_apply_once(api,uploaded):
    from concurrent.futures import ThreadPoolExecutor
    rid=request_update(api,uploaded).json()['id']
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda _:review(api,rid),range(2)))
    assert sorted(r.status_code for r in results)==[200,409],[(r.status_code,r.text) for r in results]
    d=api.call('GET',f"/documents/{uploaded['id']}").json()
    assert d['current_version']==2 and len(d['versions'])==2


def test_lazy_index_completion_updates_only_confirmed_current_authorized_sources(api,uploaded,monkeypatch):
    did=uploaded['id']
    replacement=api.call('POST',f'/documents/{did}/replace',as_user='pm',data={'reason':'Create current version','base_version':'1'},files={'file':('Current.txt',b'Current project content.','text/plain')})
    assert replacement.status_code==200
    second=api.call('POST',f'/projects/{api.project_id}/documents',files={'file':('Unconfirmed.txt',b'Not confirmed by this adapter result.','text/plain')}).json()
    with SessionLocal() as db:
        for row in db.scalars(select(m.DocumentVersion)):
            row.index_status,row.index_error='failed','Previous indexing attempt failed.'
        foreign=m.Document(project_id=api.foreign_id,name='Private.txt',created_by=api.ids['outsider'],current_version=1)
        db.add(foreign);db.flush()
        db.add(m.DocumentVersion(document_id=foreign.id,version=1,stored_path='unused.txt',original_name='Private.txt',uploaded_by=api.ids['outsider'],sections=[{'text':'Private company data.','locator':'Section 1'}],index_status='failed',index_error='Keep this error.'))
        approved=m.Meeting(project_id=api.project_id,title='Approved meeting',stored_path='unused.wav',original_name='approved.wav',created_by=api.ids['employee'],status='approved',transcript='Approved project decisions.',index_status='failed',index_error='Previous failure.')
        draft=m.Meeting(project_id=api.project_id,title='Draft meeting',stored_path='unused-draft.wav',original_name='draft.wav',created_by=api.ids['employee'],status='draft',transcript='Not approved.',index_status='failed',index_error='Keep this error.')
        db.add_all([approved,draft]);db.commit()
        foreign_id,approved_id,draft_id=foreign.id,approved.id,draft.id
    confirmations=[
        {'source_type':'document','source_id':did,'revision':2},
        {'source_type':'meeting','source_id':approved_id,'revision':1},
        {'source_type':'document','source_id':did,'revision':1},
        {'source_type':'document','source_id':foreign_id,'revision':1},
        {'source_type':'meeting','source_id':draft_id,'revision':1},
        {'source_type':['invalid'],'source_id':did,'revision':2},None,
    ]
    monkeypatch.setattr(api.fake,'answer',lambda *args:{'answer':'Indexed current sources.','citations':[],'indexed_sources':confirmations})
    response=ask(api)
    assert response.status_code==201,response.text
    assert 'indexed_sources' not in response.json()
    with SessionLocal() as db:
        versions=list(db.scalars(select(m.DocumentVersion).where(m.DocumentVersion.document_id==did).order_by(m.DocumentVersion.version)))
        assert versions[0].index_status=='failed' and versions[0].index_error
        assert versions[1].index_status=='ready' and versions[1].index_error==''
        assert db.scalar(select(m.DocumentVersion).where(m.DocumentVersion.document_id==second['id'])).index_status=='failed'
        assert db.scalar(select(m.DocumentVersion).where(m.DocumentVersion.document_id==foreign_id)).index_status=='failed'
        assert db.get(m.Meeting,approved_id).index_status=='ready' and db.get(m.Meeting,approved_id).index_error==''
        assert db.get(m.Meeting,draft_id).index_status=='failed'
    # Summary generation reads source text; it must never imply indexing success.
    monkeypatch.setattr(api.fake,'summarize',lambda *args:{'content':'Draft summary.','citations':[],'indexed_sources':[{'source_type':'document','source_id':second['id'],'revision':1}]})
    summary=api.call('POST',f'/projects/{api.project_id}/summaries/generate',as_user='pm',json={'title':'Review summary'})
    assert summary.status_code==201 and 'indexed_sources' not in summary.json()
    with SessionLocal() as db:
        assert db.scalar(select(m.DocumentVersion).where(m.DocumentVersion.document_id==second['id'])).index_status=='failed'
