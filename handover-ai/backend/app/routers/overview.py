from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, or_, update
from sqlalchemy.orm import Session
from app import models as m, views as v
from app.common import project, project_ids
from app.database import get_db
from app.security import current_user

router=APIRouter()


def activity_query(user,ids):
    stmt=select(m.Activity).where(m.Activity.company_id==user.company_id)
    if user.role!='admin':stmt=stmt.where(m.Activity.project_id.in_(ids))
    return stmt


@router.get('/activity')
def activity(project_id:int|None=None,limit:int=Query(50,ge=1,le=200),user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    ids=project_ids(db,user)
    stmt=activity_query(user,ids)
    if project_id is not None:
        project(db,user,project_id);stmt=stmt.where(m.Activity.project_id==project_id)
    return [v.activity(db,x) for x in db.scalars(stmt.order_by(m.Activity.created_at.desc(),m.Activity.id.desc()).limit(limit))]


@router.get('/dashboard')
def dashboard(user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    ids=project_ids(db,user)
    docs=select(m.Document).where(m.Document.project_id.in_(ids),m.Document.is_deleted.is_(False))
    requests=select(func.count()).select_from(m.DocumentRequest).where(m.DocumentRequest.project_id.in_(ids),m.DocumentRequest.status=='pending')
    if user.role=='employee':requests=requests.where(m.DocumentRequest.requested_by==user.id)
    meetings=select(func.count()).select_from(m.Meeting).where(m.Meeting.project_id.in_(ids))
    if user.role=='employee':meetings=meetings.where(or_(m.Meeting.status=='approved',m.Meeting.created_by==user.id))
    recent=db.scalars(activity_query(user,ids).order_by(m.Activity.created_at.desc(),m.Activity.id.desc()).limit(8))
    return {'project_count':len(ids),
            'document_count':db.scalar(select(func.count()).select_from(docs.subquery())),
            'pending_requests':db.scalar(requests),'meeting_count':db.scalar(meetings),
            'recent_activity':[v.activity(db,x) for x in recent],
            'recent_documents':[v.document(db,x) for x in db.scalars(docs.order_by(m.Document.created_at.desc()).limit(6))]}


@router.get('/notifications')
def notifications(user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    ids=project_ids(db,user)
    query=select(m.Notification).where(m.Notification.user_id==user.id,or_(m.Notification.project_id.is_(None),m.Notification.project_id.in_(ids)))
    return [v.notification(x) for x in db.scalars(query.order_by(m.Notification.created_at.desc()).limit(200))]


@router.post('/notifications/read-all')
def read_all(user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    db.execute(update(m.Notification).where(m.Notification.user_id==user.id).values(is_read=True));db.commit()
    return {'message':'Notifications marked as read.'}


@router.post('/notifications/{notification_id}/read')
def read_one(notification_id:int,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    notification=db.scalar(select(m.Notification).where(m.Notification.id==notification_id,m.Notification.user_id==user.id))
    if not notification:raise HTTPException(404,'Notification not found.')
    notification.is_read=True;db.commit()
    return v.notification(notification)
