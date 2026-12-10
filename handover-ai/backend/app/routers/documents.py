from typing import Literal
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app import models as m, schemas as s, views as v
from app.common import (document, project, project_ids, roles, log, notify, notify_pms,
                        save_upload, cleanup_upload, index_document)
from app.database import get_db
from app.security import current_user

router=APIRouter()


def reason_text(value:str):
    value=value.strip()
    if len(value)<3 or len(value)>1000: raise HTTPException(422,'Give a reason containing 3 to 1,000 characters.')
    return value


def stale_pending(db:Session,d:m.Document,p:m.Project):
    pending=db.scalar(select(m.DocumentRequest).where(m.DocumentRequest.document_id==d.id,m.DocumentRequest.status=='pending').with_for_update())
    if pending:
        pending.status='stale'
        pending.review_note='A project manager replaced the document after this request was submitted. Submit a new request for the current version.'
        pending.reviewed_at=m.utcnow()
        notify(db,pending.requested_by,'Request needs resubmission',pending.review_note,p.id,pending.id)


@router.get('/projects/{project_id}/documents')
def list_documents(project_id:int,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    p=project(db,user,project_id)
    return [v.document(db,d) for d in db.scalars(select(m.Document).where(m.Document.project_id==p.id,m.Document.is_deleted.is_(False)).order_by(m.Document.created_at.desc()))]


@router.post('/projects/{project_id}/documents',status_code=201)
def upload_document(project_id:int,background:BackgroundTasks,file:UploadFile=File(...),user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    roles(user,'pm','employee')
    p=project(db,user,project_id,write=True)
    relative,filename,sections=save_upload(file)
    d=m.Document(project_id=p.id,name=filename,created_by=user.id,current_version=1)
    try:
        db.add(d); db.flush()
        db.add(m.DocumentVersion(document_id=d.id,version=1,stored_path=relative,original_name=filename,
                                 uploaded_by=user.id,sections=sections))
        log(db,user,'document_uploaded',p,filename)
        db.commit()
    except IntegrityError:
        db.rollback();cleanup_upload(relative)
        raise HTTPException(409,'A document with this name already exists or is retained in deleted history. Use a different name or request an update.')
    except Exception:
        db.rollback();cleanup_upload(relative);raise
    background.add_task(index_document,d.id,1)
    return v.document(db,d)


@router.get('/documents/{document_id}')
def document_detail(document_id:int,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    d,p=document(db,user,document_id)
    return v.document(db,d,history=True)


@router.get('/documents/{document_id}/versions/{version}/preview')
def preview(document_id:int,version:int,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    d,p=document(db,user,document_id)
    row=db.scalar(select(m.DocumentVersion).where(m.DocumentVersion.document_id==d.id,m.DocumentVersion.version==version))
    if not row: raise HTTPException(404,'Version not found.')
    return {'name':d.name,'version':row.version,'sections':row.sections}


@router.post('/documents/{document_id}/replace')
def replace(document_id:int,background:BackgroundTasks,file:UploadFile=File(...),reason:str=Form(...,min_length=3,max_length=1000),base_version:int=Form(...,ge=1),user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    roles(user,'pm')
    d,p=document(db,user,document_id,write=True,lock=True)
    reason=reason_text(reason)
    if d.current_version!=base_version: raise HTTPException(409,'The document changed. Refresh it and retry against the current version.')
    relative,filename,sections=save_upload(file)
    try:
        changed=db.execute(update(m.Document).where(m.Document.id==d.id,m.Document.current_version==base_version,m.Document.is_deleted.is_(False)).values(current_version=base_version+1))
        if changed.rowcount!=1: raise HTTPException(409,'The document changed while uploading. Refresh and retry.')
        db.add(m.DocumentVersion(document_id=d.id,version=base_version+1,stored_path=relative,original_name=filename,
                                 reason=reason,uploaded_by=user.id,sections=sections))
        stale_pending(db,d,p)
        log(db,user,'document_replaced',p,f'{d.name}: version {base_version+1}. {reason}')
        if d.created_by!=user.id: notify(db,d.created_by,'Document updated',f'{d.name} was updated by {user.full_name}.',p.id)
        db.commit();db.refresh(d)
    except Exception:
        db.rollback();cleanup_upload(relative);raise
    background.add_task(index_document,d.id,d.current_version)
    return v.document(db,d,history=True)


@router.post('/documents/{document_id}/reindex')
def reindex(document_id:int,background:BackgroundTasks,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    roles(user,'pm')
    d,p=document(db,user,document_id,write=True)
    row=db.scalar(select(m.DocumentVersion).where(m.DocumentVersion.document_id==d.id,m.DocumentVersion.version==d.current_version))
    row.index_status,row.index_error='pending',''
    log(db,user,'document_reindex_requested',p,d.name);db.commit()
    background.add_task(index_document,d.id,d.current_version)
    return v.document(db,d)


@router.post('/documents/{document_id}/requests',status_code=201)
def create_request(document_id:int,kind:Literal['update','delete']=Form(...),reason:str=Form(...,min_length=3,max_length=1000),base_version:int=Form(...,ge=1),file:UploadFile|None=File(None),user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    roles(user,'employee')
    d,p=document(db,user,document_id,write=True,lock=True)
    if d.created_by!=user.id: raise HTTPException(403,'You may only request changes to documents you uploaded.')
    reason=reason_text(reason)
    if d.current_version!=base_version: raise HTTPException(409,'The document changed. Refresh and submit against its current version.')
    if db.scalar(select(m.DocumentRequest.id).where(m.DocumentRequest.document_id==d.id,m.DocumentRequest.status=='pending')):
        raise HTTPException(409,'A request for this document is already pending. Cancel it before submitting another.')
    relative,filename,sections=None,None,[]
    if kind=='update':
        if file is None: raise HTTPException(422,'A replacement file is required.')
        relative,filename,sections=save_upload(file)
    elif file is not None:
        file.file.close();raise HTTPException(422,'Deletion requests do not accept a replacement file.')
    r=m.DocumentRequest(document_id=d.id,project_id=p.id,kind=kind,reason=reason,base_version=base_version,
                        requested_by=user.id,stored_path=relative,original_name=filename,sections=sections)
    try:
        # A conditional write also serializes SQLite transactions after the validation read.
        changed=db.execute(update(m.Document).where(m.Document.id==d.id,m.Document.current_version==base_version,m.Document.is_deleted.is_(False)).values(current_version=base_version))
        if changed.rowcount!=1: raise HTTPException(409,'The document changed while preparing your request. Refresh and retry.')
        db.add(r);db.flush()
        log(db,user,'document_request_submitted',p,f'{kind}: {d.name}. {reason}')
        notify_pms(db,p,'Document approval requested',f'{user.full_name} requested {kind} of {d.name}.',r.id)
        db.commit()
    except IntegrityError:
        db.rollback();cleanup_upload(relative);raise HTTPException(409,'A request for this document is already pending.')
    except Exception:
        db.rollback();cleanup_upload(relative);raise
    return v.request(db,r)


@router.get('/requests')
def requests(project_id:int|None=None,status:Literal['pending','approved','rejected','cancelled','stale']|None=None,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    ids=project_ids(db,user)
    if project_id is not None:
        project(db,user,project_id);ids=[project_id]
    stmt=select(m.DocumentRequest).where(m.DocumentRequest.project_id.in_(ids))
    if user.role=='employee': stmt=stmt.where(m.DocumentRequest.requested_by==user.id)
    if status: stmt=stmt.where(m.DocumentRequest.status==status)
    return [v.request(db,r) for r in db.scalars(stmt.order_by(m.DocumentRequest.created_at.desc()).limit(500))]


def request_access(db:Session,user:m.User,request_id:int,*,write=False,lock=False):
    stmt=select(m.DocumentRequest).where(m.DocumentRequest.id==request_id)
    if lock:stmt=stmt.with_for_update()
    r=db.scalar(stmt)
    if not r:raise HTTPException(404,'Request not found.')
    p=project(db,user,r.project_id,write=write)
    if user.role=='employee' and r.requested_by!=user.id:raise HTTPException(404,'Request not found.')
    return r,p


@router.get('/requests/{request_id}/preview')
def request_preview(request_id:int,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    r,p=request_access(db,user,request_id)
    if user.role!='pm' and r.requested_by!=user.id:raise HTTPException(403,'Only the requester or project manager may preview a proposed file.')
    if r.kind!='update':raise HTTPException(400,'This is a deletion request; there is no replacement file.')
    return {'name':r.original_name,'version':r.base_version+1,'sections':r.sections}


@router.post('/requests/{request_id}/review')
def review(request_id:int,data:s.RequestReview,background:BackgroundTasks,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    roles(user,'pm')
    # Lock the document before the request everywhere to avoid reversed-order deadlocks.
    existing=db.get(m.DocumentRequest,request_id)
    if not existing:raise HTTPException(404,'Request not found.')
    p=project(db,user,existing.project_id,write=True)
    d=db.scalar(select(m.Document).where(m.Document.id==existing.document_id).with_for_update())
    r=db.scalar(select(m.DocumentRequest).where(m.DocumentRequest.id==request_id).with_for_update().execution_options(populate_existing=True))
    if r.status!='pending':raise HTTPException(409,f'This request is already {r.status}.')
    requester=db.get(m.User,r.requested_by)
    if not requester or not requester.is_active or not db.scalar(select(m.ProjectMember.id).where(m.ProjectMember.user_id==r.requested_by,m.ProjectMember.project_id==p.id)):
        if data.decision=='approve':raise HTTPException(409,'The requester is no longer an active member. Reject this request instead.')
    if data.decision=='reject':
        if not data.note.strip():raise HTTPException(422,'Give a short reason for rejecting this request.')
        new_status='rejected'
    else:
        if d.is_deleted or d.current_version!=r.base_version:
            r.status='stale';r.review_note='The document changed after submission. Submit a new request for its current version.';r.reviewed_at=m.utcnow()
            notify(db,r.requested_by,'Request needs resubmission',r.review_note,p.id,r.id);db.commit()
            raise HTTPException(409,r.review_note)
        values={'current_version':r.base_version+1} if r.kind=='update' else {'is_deleted':True,'deleted_at':m.utcnow()}
        changed=db.execute(update(m.Document).where(m.Document.id==d.id,m.Document.current_version==r.base_version,m.Document.is_deleted.is_(False)).values(**values))
        if changed.rowcount!=1:
            db.rollback();raise HTTPException(409,'The document changed during review. Refresh the request.')
        if r.kind=='update':
            db.add(m.DocumentVersion(document_id=d.id,version=r.base_version+1,stored_path=r.stored_path,
                                     original_name=r.original_name,reason=r.reason,uploaded_by=r.requested_by,sections=r.sections))
        new_status='approved'
    changed=db.execute(update(m.DocumentRequest).where(m.DocumentRequest.id==r.id,m.DocumentRequest.status=='pending').values(
        status=new_status,reviewed_by=user.id,reviewed_at=m.utcnow(),review_note=data.note))
    if changed.rowcount!=1:
        db.rollback();raise HTTPException(409,'Another reviewer already handled this request.')
    log(db,user,f'document_request_{new_status}',p,f'{r.kind}: {d.name}. {data.note}')
    notify(db,r.requested_by,f'Request {new_status}',f'Your {r.kind} request for {d.name} was {new_status}. {data.note}',p.id,r.id)
    db.commit();db.refresh(r)
    if r.status=='approved' and r.kind=='update':background.add_task(index_document,d.id,r.base_version+1)
    return v.request(db,r)


@router.post('/requests/{request_id}/cancel')
def cancel(request_id:int,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    r,p=request_access(db,user,request_id,write=True,lock=True)
    if r.requested_by!=user.id:raise HTTPException(403,'Only the requester can cancel this request.')
    changed=db.execute(update(m.DocumentRequest).where(m.DocumentRequest.id==r.id,m.DocumentRequest.status=='pending').values(status='cancelled',reviewed_at=m.utcnow()))
    if changed.rowcount!=1:raise HTTPException(409,'Only pending requests can be cancelled.')
    log(db,user,'document_request_cancelled',p,f'Request {r.id}')
    db.commit();db.refresh(r)
    return v.request(db,r)
