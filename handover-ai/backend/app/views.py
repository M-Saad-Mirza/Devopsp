from datetime import timezone
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app import models as m
from app.common import name


def iso(value):
    if value is None: return None
    if value.tzinfo is None: value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def user(db: Session, u: m.User):
    company = db.get(m.Company, u.company_id)
    return {'id':u.id,'username':u.username,'full_name':u.full_name,'role':u.role,
            'company_id':u.company_id,'company_name':company.name,'is_active':u.is_active}


def project(db: Session, p: m.Project):
    return {'id':p.id,'code':p.code,'name':p.name,'description':p.description,'status':p.status,
            'created_at':iso(p.created_at),
            'member_count': db.scalar(select(func.count()).select_from(m.ProjectMember).where(m.ProjectMember.project_id == p.id)),
            'document_count': db.scalar(select(func.count()).select_from(m.Document).where(m.Document.project_id == p.id, m.Document.is_deleted.is_(False)))}


def document(db: Session, d: m.Document, *, history=False):
    v = db.scalar(select(m.DocumentVersion).where(m.DocumentVersion.document_id == d.id, m.DocumentVersion.version == d.current_version))
    pending = db.scalar(select(m.DocumentRequest.id).where(m.DocumentRequest.document_id == d.id, m.DocumentRequest.status == 'pending'))
    value = {'id':d.id,'project_id':d.project_id,'name':d.name,'created_by':d.created_by,
             'uploaded_by':name(db,d.created_by),'created_at':iso(d.created_at),
             'current_version':d.current_version,'index_status':v.index_status if v else 'pending',
             'index_error':v.index_error if v else '', 'is_deleted':d.is_deleted, 'pending_request_id':pending}
    if history:
        versions = db.scalars(select(m.DocumentVersion).where(m.DocumentVersion.document_id == d.id).order_by(m.DocumentVersion.version.desc()))
        value['versions'] = [{'id':x.id,'version':x.version,'original_name':x.original_name,'reason':x.reason,
                              'uploaded_by':name(db,x.uploaded_by),'created_at':iso(x.created_at),
                              'is_current':x.version==d.current_version,'index_status':x.index_status} for x in versions]
    return value


def request(db: Session, r: m.DocumentRequest):
    p, d = db.get(m.Project,r.project_id), db.get(m.Document,r.document_id)
    return {'id':r.id,'project_id':r.project_id,'project_name':p.name,'document_id':r.document_id,'document_name':d.name,
            'kind':r.kind,'reason':r.reason,'base_version':r.base_version,'status':r.status,
            'requested_by':r.requested_by,'requester_name':name(db,r.requested_by),'created_at':iso(r.created_at),
            'reviewed_at':iso(r.reviewed_at),'reviewer_name':name(db,r.reviewed_by) if r.reviewed_by else None,
            'review_note':r.review_note}


def meeting(db: Session, mt: m.Meeting):
    return {'id':mt.id,'project_id':mt.project_id,'title':mt.title,'status':mt.status,'created_by':mt.created_by,
            'uploader_name':name(db,mt.created_by),'created_at':iso(mt.created_at),'transcript':mt.transcript,
            'items':mt.items,'error':mt.error,'index_status':mt.index_status,'index_error':mt.index_error}


def chat(c: m.Chat):
    return {'id':c.id,'project_id':c.project_id,'title':c.title,'created_at':iso(c.created_at)}


def message(msg: m.ChatMessage):
    return {'id':msg.id,'role':msg.role,'content':msg.content,'created_at':iso(msg.created_at),'citations':msg.citations}


def summary(db: Session, s: m.Summary):
    return {'id':s.id,'project_id':s.project_id,'title':s.title,'content':s.content,'status':s.status,
            'created_by':s.created_by,'author_name':name(db,s.created_by),'created_at':iso(s.created_at),
            'updated_at':iso(s.updated_at),'citations':s.citations}


def activity(db: Session, a: m.Activity):
    p = db.get(m.Project,a.project_id) if a.project_id else None
    return {'id':a.id,'action':a.action,'actor_name':name(db,a.actor_id),'project_id':a.project_id,
            'project_name':p.name if p else None,'details':a.details,'created_at':iso(a.created_at)}


def notification(n: m.Notification):
    return {'id':n.id,'title':n.title,'message':n.message,'is_read':n.is_read,'created_at':iso(n.created_at),
            'project_id':n.project_id,'request_id':n.request_id}
