from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, delete, update
from sqlalchemy.orm import Session
from app import models as m, schemas as s, views as v
from app.common import project, roles, log, current_sources, notify
from app.database import get_db
from app.security import current_user
from app.services.ai import get_ai, AIError

router=APIRouter()


def chat_access(db:Session,user:m.User,chat_id:int,*,lock=False):
    stmt=select(m.Chat).where(m.Chat.id==chat_id,m.Chat.user_id==user.id)
    if lock:stmt=stmt.with_for_update()
    chat=db.scalar(stmt)
    if not chat:raise HTTPException(404,'Conversation not found.')
    p=project(db,user,chat.project_id)
    return chat,p


def source_keys(sources):
    return {(x['source_type'],x['source_id'],x['revision']) for x in sources}


def revalidate(db:Session,user:m.User,p:m.Project,sources,token_version,*,write=False,required_role=None):
    db.expire_all()
    db.refresh(user)
    if not user.is_active or user.token_version != token_version:raise HTTPException(401,'Your session changed while the AI was responding. Sign in again.')
    if required_role:roles(user,required_role)
    project(db,user,p.id,write=write)
    if source_keys(current_sources(db,p))!=source_keys(sources):
        raise HTTPException(409,'Project knowledge changed while the AI was responding. Please send your question again.')


def record_indexed_sources(db:Session,p:m.Project,sources,indexed):
    # This metadata is internal to the AI adapter. Only entries in the same
    # revalidated SQL allow-list may update visible indexing state.
    if not isinstance(indexed,list):return
    allowed=source_keys(sources)
    seen=set()
    for entry in indexed:
        if not isinstance(entry,dict):continue
        kind,source_id,revision=entry.get('source_type'),entry.get('source_id'),entry.get('revision')
        if not isinstance(kind,str) or type(source_id) is not int or type(revision) is not int:continue
        key=(kind,source_id,revision)
        if key not in allowed or key in seen:continue
        seen.add(key)
        if kind=='document':
            current_document=select(m.Document.id).where(m.Document.id==source_id,m.Document.project_id==p.id,
                m.Document.current_version==revision,m.Document.is_deleted.is_(False))
            db.execute(update(m.DocumentVersion).where(m.DocumentVersion.document_id.in_(current_document),
                m.DocumentVersion.version==revision).values(index_status='ready',index_error=''))
        elif kind=='meeting' and revision==1:
            db.execute(update(m.Meeting).where(m.Meeting.id==source_id,m.Meeting.project_id==p.id,
                m.Meeting.status=='approved').values(index_status='ready',index_error=''))


@router.get('/projects/{project_id}/chats')
def chats(project_id:int,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    p=project(db,user,project_id)
    return [v.chat(c) for c in db.scalars(select(m.Chat).where(m.Chat.project_id==p.id,m.Chat.user_id==user.id).order_by(m.Chat.created_at.desc()))]


@router.post('/projects/{project_id}/chats',status_code=201)
def create_chat(project_id:int,data:s.ChatCreate,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    p=project(db,user,project_id)
    c=m.Chat(project_id=p.id,user_id=user.id,title=data.title)
    db.add(c);db.commit()
    return v.chat(c)


@router.get('/chats/{chat_id}')
def get_chat(chat_id:int,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    c,p=chat_access(db,user,chat_id)
    result=v.chat(c)
    result['messages']=[v.message(msg) for msg in db.scalars(select(m.ChatMessage).where(m.ChatMessage.chat_id==c.id).order_by(m.ChatMessage.id))]
    return result


@router.post('/chats/{chat_id}/messages',status_code=201)
def send_message(chat_id:int,data:s.MessageCreate,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    c,p=chat_access(db,user,chat_id,lock=True)
    messages=list(db.scalars(select(m.ChatMessage).where(m.ChatMessage.chat_id==c.id).order_by(m.ChatMessage.id.desc()).limit(12)))
    history=[{'role':msg.role,'content':msg.content} for msg in reversed(messages)]
    sources=current_sources(db,p)
    token_version=user.token_version
    try:answer=get_ai().answer(data.content,sources,history)
    except AIError as exc:raise HTTPException(503,str(exc)) from exc
    revalidate(db,user,p,sources,token_version)
    record_indexed_sources(db,p,sources,answer.get('indexed_sources',[]))
    # Both messages commit together. A failed AI request does not leave an orphan user message.
    db.add(m.ChatMessage(chat_id=c.id,role='user',content=data.content))
    response=m.ChatMessage(chat_id=c.id,role='assistant',content=answer['answer'],citations=answer.get('citations',[]))
    db.add(response)
    if not messages and c.title=='New conversation':c.title=data.content[:80]
    log(db,user,'question_answered',p,f'Conversation {c.id}')
    db.commit()
    return v.message(response)


@router.delete('/chats/{chat_id}')
def delete_chat(chat_id:int,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    c,p=chat_access(db,user,chat_id)
    db.execute(delete(m.ChatMessage).where(m.ChatMessage.chat_id==c.id))
    db.delete(c);db.commit()
    return {'message':'Conversation deleted.'}


@router.get('/projects/{project_id}/summaries')
def summaries(project_id:int,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    p=project(db,user,project_id)
    stmt=select(m.Summary).where(m.Summary.project_id==p.id)
    if user.role=='employee':stmt=stmt.where(m.Summary.status=='published')
    return [v.summary(db,x) for x in db.scalars(stmt.order_by(m.Summary.updated_at.desc()))]


@router.post('/projects/{project_id}/summaries/generate',status_code=201)
def generate_summary(project_id:int,data:s.SummaryGenerate,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    roles(user,'pm')
    p=project(db,user,project_id,write=True)
    sources=current_sources(db,p)
    if not sources:raise HTTPException(400,'Upload documents or approve a meeting before generating a handover summary.')
    token_version=user.token_version
    try:result=get_ai().summarize(sources)
    except AIError as exc:raise HTTPException(503,str(exc)) from exc
    revalidate(db,user,p,sources,token_version,write=True,required_role='pm')
    item=m.Summary(project_id=p.id,title=data.title,content=result['content'],citations=result.get('citations',[]),created_by=user.id)
    db.add(item);log(db,user,'summary_generated',p,data.title);db.commit()
    return v.summary(db,item)


@router.post('/projects/{project_id}/summaries',status_code=201)
def create_summary(project_id:int,data:s.SummaryCreate,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    roles(user,'pm')
    p=project(db,user,project_id,write=True)
    item=m.Summary(project_id=p.id,title=data.title,content=data.content,created_by=user.id)
    db.add(item);log(db,user,'summary_created',p,data.title);db.commit()
    return v.summary(db,item)


@router.patch('/summaries/{summary_id}')
def edit_summary(summary_id:int,data:s.SummaryUpdate,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    roles(user,'pm')
    item=db.scalar(select(m.Summary).where(m.Summary.id==summary_id).with_for_update())
    if not item:raise HTTPException(404,'Summary not found.')
    p=project(db,user,item.project_id,write=True)
    previous=item.status
    for key,value in data.model_dump(exclude_none=True,exclude_unset=True).items():setattr(item,key,value)
    item.updated_at=m.utcnow()
    if item.status=='published' and previous!='published':
        ids=db.scalars(select(m.User.id).join(m.ProjectMember).where(m.ProjectMember.project_id==p.id,m.User.is_active.is_(True),m.User.id!=user.id))
        for uid in ids:notify(db,uid,'Handover summary published',f'{item.title} is ready to read.',p.id)
    log(db,user,'summary_updated',p,f'{item.title} ({item.status})');db.commit()
    return v.summary(db,item)
