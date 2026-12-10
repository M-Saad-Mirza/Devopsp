import logging
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select, update, or_
from sqlalchemy.orm import Session
from app import models as m, schemas as s, views as v
from app.common import project, roles, log, notify_pms, notify, save_upload, cleanup_upload, index_meeting
from app.config import get_settings
from app.database import get_db, SessionLocal
from app.security import current_user
from app.services.ai import AIError, get_ai

router=APIRouter()
logger=logging.getLogger(__name__)


def meeting_access(db:Session,user:m.User,meeting_id:int,*,write=False,lock=False):
    stmt=select(m.Meeting).where(m.Meeting.id==meeting_id)
    if lock:stmt=stmt.with_for_update()
    mt=db.scalar(stmt)
    if not mt:raise HTTPException(404,'Meeting not found.')
    p=project(db,user,mt.project_id,write=write)
    if user.role=='employee' and mt.status!='approved' and mt.created_by!=user.id:
        raise HTTPException(404,'Meeting not found.')
    return mt,p


def process_recording(meeting_id:int):
    """A durable status survives crashes; restart marks interrupted jobs as retryable."""
    with SessionLocal() as db:
        mt=db.get(m.Meeting,meeting_id)
        if not mt or mt.status!='processing':return
        stored_path=mt.stored_path
    transcript=''
    try:
        transcript=get_ai().transcribe(get_settings().data_dir / stored_path)
        if not transcript.strip():raise AIError('No speech could be recognized. Try a clearer recording, or ask your PM to enter the transcript.')
        items=get_ai().extract_items(transcript)
        items=[s.MeetingItem.model_validate(item).model_dump() for item in items]
        state,error='draft',''
    except Exception as exc:
        logger.warning('Meeting processing failed: %s',type(exc).__name__)
        items=[]
        error=str(exc)[:900] if isinstance(exc,AIError) else 'Processing failed. Check the local AI setup and retry, or ask your PM to enter the transcript.'
        # Preserve successful transcription even if action extraction is unavailable.
        state='draft' if transcript.strip() else 'failed'
    with SessionLocal() as db:
        mt=db.get(m.Meeting,meeting_id)
        if not mt or mt.status!='processing':return
        mt.transcript,mt.items,mt.status,mt.error=transcript,items,state,error
        p=db.get(m.Project,mt.project_id)
        if state=='draft':notify_pms(db,p,'Meeting ready for review',f'{mt.title} has a transcript awaiting review.')
        else:notify(db,mt.created_by,'Meeting processing needs attention',f'{mt.title}: {error}',p.id)
        db.commit()


@router.get('/projects/{project_id}/meetings')
def meetings(project_id:int,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    p=project(db,user,project_id)
    stmt=select(m.Meeting).where(m.Meeting.project_id==p.id)
    if user.role=='employee':stmt=stmt.where(or_(m.Meeting.status=='approved',m.Meeting.created_by==user.id))
    return [v.meeting(db,x) for x in db.scalars(stmt.order_by(m.Meeting.created_at.desc()))]


@router.post('/projects/{project_id}/meetings',status_code=201)
def upload_meeting(project_id:int,title:str=Form(...,min_length=2,max_length=200),file:UploadFile=File(...),user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    roles(user,'pm','employee')
    p=project(db,user,project_id,write=True)
    title=title.strip()
    if len(title)<2:raise HTTPException(422,'Enter a meeting title with at least two characters.')
    relative,filename,_=save_upload(file,audio=True)
    mt=m.Meeting(project_id=p.id,title=title,stored_path=relative,original_name=filename,created_by=user.id)
    try:
        db.add(mt);log(db,user,'meeting_uploaded',p,title);db.commit()
    except Exception:
        db.rollback();cleanup_upload(relative);raise
    return v.meeting(db,mt)


@router.get('/meetings/{meeting_id}')
def meeting_detail(meeting_id:int,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    mt,p=meeting_access(db,user,meeting_id)
    return v.meeting(db,mt)


@router.post('/meetings/{meeting_id}/process',status_code=202)
def process(meeting_id:int,background:BackgroundTasks,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    roles(user,'pm','employee')
    mt,p=meeting_access(db,user,meeting_id,write=True,lock=True)
    if user.role!='pm' and mt.created_by!=user.id:raise HTTPException(403,'Only the uploader or project manager can process this recording.')
    changed=db.execute(update(m.Meeting).where(m.Meeting.id==mt.id,m.Meeting.status.in_(['uploaded','failed'])).values(status='processing',error=''))
    if changed.rowcount!=1:raise HTTPException(409,'Only an unprocessed or failed recording can be processed. Drafts are ready for PM review.')
    log(db,user,'meeting_processing_started',p,mt.title);db.commit();db.refresh(mt)
    background.add_task(process_recording,mt.id)
    return v.meeting(db,mt)


@router.patch('/meetings/{meeting_id}')
def edit_meeting(meeting_id:int,data:s.MeetingUpdate,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    roles(user,'pm')
    mt,p=meeting_access(db,user,meeting_id,write=True,lock=True)
    if mt.status in ('processing','approved'):raise HTTPException(409,'Processing or approved meetings cannot be edited.')
    changes=data.model_dump(exclude_none=True,exclude_unset=True)
    for k,value in changes.items():setattr(mt,k,value)
    mt.status='draft' if mt.transcript.strip() else 'uploaded'
    mt.error=''
    log(db,user,'meeting_edited',p,mt.title);db.commit()
    return v.meeting(db,mt)


@router.post('/meetings/{meeting_id}/approve')
def approve(meeting_id:int,background:BackgroundTasks,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    roles(user,'pm')
    mt,p=meeting_access(db,user,meeting_id,write=True,lock=True)
    if mt.status!='draft' or not mt.transcript.strip():raise HTTPException(409,'A nonempty draft transcript is required before approval.')
    changed=db.execute(update(m.Meeting).where(m.Meeting.id==mt.id,m.Meeting.status=='draft').values(status='approved',approved_by=user.id,error=''))
    if changed.rowcount!=1:raise HTTPException(409,'The meeting was already reviewed.')
    log(db,user,'meeting_approved',p,mt.title)
    members=db.scalars(select(m.User.id).join(m.ProjectMember).where(m.ProjectMember.project_id==p.id,m.User.is_active.is_(True),m.User.id!=user.id))
    for uid in members:notify(db,uid,'Meeting approved',f'{mt.title} is available in project knowledge.',p.id)
    db.commit();db.refresh(mt)
    background.add_task(index_meeting,mt.id)
    return v.meeting(db,mt)


@router.post('/meetings/{meeting_id}/reindex')
def reindex_meeting(meeting_id:int,background:BackgroundTasks,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    roles(user,'pm')
    mt,p=meeting_access(db,user,meeting_id,write=True)
    if mt.status!='approved':raise HTTPException(409,'Approve the meeting before indexing it.')
    mt.index_status,mt.index_error='pending','';db.commit()
    background.add_task(index_meeting,mt.id)
    return v.meeting(db,mt)
