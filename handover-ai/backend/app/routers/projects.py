from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app import models as m, schemas as s, views as v
from app.common import project, project_ids, roles, log, notify
from app.database import get_db
from app.security import current_user

router = APIRouter()


@router.get('/projects')
def list_projects(user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    return [v.project(db,p) for p in db.scalars(select(m.Project).where(m.Project.id.in_(project_ids(db,user))).order_by(m.Project.created_at.desc()))]


@router.post('/projects',status_code=201)
def create_project(data: s.ProjectCreate,user: m.User=Depends(current_user),db: Session=Depends(get_db)):
    roles(user,'admin','pm')
    p=m.Project(company_id=user.company_id,code=data.code,name=data.name,description=data.description,created_by=user.id)
    try:
        db.add(p); db.flush()
        if user.role=='pm': db.add(m.ProjectMember(project_id=p.id,user_id=user.id))
        log(db,user,'project_created',p,p.name)
        db.commit()
    except IntegrityError:
        db.rollback(); raise HTTPException(409,'That project code is already in use in your company.')
    return v.project(db,p)


@router.patch('/projects/{project_id}')
def edit_project(project_id:int,data:s.ProjectUpdate,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    roles(user,'admin','pm')
    p=project(db,user,project_id,lock=True)
    for k,value in data.model_dump(exclude_none=True,exclude_unset=True).items(): setattr(p,k,value)
    log(db,user,'project_updated',p,p.name)
    db.commit()
    return v.project(db,p)


@router.get('/projects/{project_id}/members')
def list_members(project_id:int,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    p=project(db,user,project_id)
    users=db.scalars(select(m.User).join(m.ProjectMember).where(m.ProjectMember.project_id==p.id,m.User.company_id==p.company_id).order_by(m.User.full_name))
    return [v.user(db,x) for x in users]


@router.post('/projects/{project_id}/members',status_code=201)
def add_member(project_id:int,data:s.MemberCreate,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    roles(user,'admin','pm')
    db.execute(update(m.Company).where(m.Company.id==user.company_id).values(name=m.Company.name))
    p=project(db,user,project_id,write=True,lock=True)
    target=db.scalar(select(m.User).where(m.User.id==data.user_id,m.User.company_id==user.company_id,m.User.is_active.is_(True)))
    if not target: raise HTTPException(404,'Active user not found in your company.')
    if target.role=='admin': raise HTTPException(400,'Administrators already have company-wide viewing access; assign a PM or employee.')
    db.add(m.ProjectMember(project_id=p.id,user_id=target.id))
    log(db,user,'member_added',p,target.full_name)
    notify(db,target.id,'Project assigned',f'You were added to {p.name}.',p.id)
    try: db.commit()
    except IntegrityError:
        db.rollback(); raise HTTPException(409,'This user is already assigned to the project.')
    return v.user(db,target)


@router.delete('/projects/{project_id}/members/{user_id}')
def remove_member(project_id:int,user_id:int,user:m.User=Depends(current_user),db:Session=Depends(get_db)):
    roles(user,'admin','pm')
    db.execute(update(m.Company).where(m.Company.id==user.company_id).values(name=m.Company.name))
    p=project(db,user,project_id,write=True,lock=True)
    member=db.scalar(select(m.ProjectMember).where(m.ProjectMember.project_id==p.id,m.ProjectMember.user_id==user_id))
    if not member: raise HTTPException(404,'Membership not found.')
    target=db.get(m.User,user_id)
    if target.role=='pm' and target.is_active:
        other=db.scalar(select(func.count()).select_from(m.ProjectMember).join(m.User).where(m.ProjectMember.project_id==p.id,m.User.id!=user_id,m.User.role=='pm',m.User.is_active.is_(True)))
        if not other: raise HTTPException(409,'Assign another active project manager before removing the last one.')
    db.delete(member)
    log(db,user,'member_removed',p,target.full_name)
    db.commit()
    return {'message':'Member removed.'}
