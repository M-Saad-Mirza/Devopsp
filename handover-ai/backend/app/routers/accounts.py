from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select, func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app import models as m, schemas as s, views as v
from app.common import roles, log
from app.database import get_db
from app.security import current_user, verify_password, hash_password, create_access_token, check_login_rate, DUMMY_HASH

router = APIRouter()


@router.post('/auth/login')
def login(data: s.Login, request: Request, db: Session = Depends(get_db)):
    check_login_rate(request.client.host if request.client else 'local')
    user = db.scalar(select(m.User).where(m.User.username == data.username.strip().lower()))
    valid = verify_password(data.password, user.password_hash if user else DUMMY_HASH)
    if not user or not valid or not user.is_active:
        raise HTTPException(401, 'Incorrect username or password.', headers={'WWW-Authenticate':'Bearer'})
    log(db,user,'signed_in')
    db.commit()
    return {'access_token':create_access_token(user),'token_type':'bearer','user':v.user(db,user)}


@router.get('/auth/me')
def me(user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    return v.user(db,user)


@router.post('/auth/password')
def change_password(data: s.PasswordChange, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(data.current_password,user.password_hash):
        raise HTTPException(400,'Current password is incorrect.')
    if data.current_password == data.new_password:
        raise HTTPException(400,'Choose a different new password.')
    user.password_hash = hash_password(data.new_password)
    user.token_version += 1
    log(db,user,'password_changed')
    db.commit()
    return {'message':'Password changed. Please sign in again.'}


@router.get('/users/directory')
def directory(user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    roles(user,'admin','pm')
    users = db.scalars(select(m.User).where(m.User.company_id==user.company_id).order_by(m.User.full_name))
    return [{'id':x.id,'username':x.username,'full_name':x.full_name,'role':x.role,'is_active':x.is_active} for x in users]


@router.get('/users')
def users(user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    roles(user,'admin')
    return [v.user(db,x) for x in db.scalars(select(m.User).where(m.User.company_id==user.company_id).order_by(m.User.full_name))]


@router.post('/users', status_code=201)
def create_user(data: s.UserCreate, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    roles(user,'admin')
    full_name = data.full_name.strip()
    if len(full_name)<2: raise HTTPException(422,'Full name must contain at least two characters.')
    new = m.User(company_id=user.company_id,username=data.username.lower(),full_name=full_name,
                 password_hash=hash_password(data.password),role=data.role)
    db.add(new)
    log(db,user,'user_created',details=f'{new.username} ({new.role})')
    try: db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409,'That username is already in use.')
    return v.user(db,new)


@router.patch('/users/{user_id}')
def edit_user(user_id: int, data: s.UserUpdate, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    roles(user,'admin')
    # Serialize admin membership changes per company, protecting the last active admin.
    db.execute(update(m.Company).where(m.Company.id==user.company_id).values(name=m.Company.name))
    target = db.scalar(select(m.User).where(m.User.id==user_id,m.User.company_id==user.company_id).with_for_update())
    if not target: raise HTTPException(404,'User not found.')
    changes = data.model_dump(exclude_unset=True,exclude_none=True)
    if target.id == user.id and (changes.get('is_active') is False or changes.get('role',user.role)!='admin'):
        raise HTTPException(400,'You cannot deactivate or demote your own administrator account.')
    removes_admin = target.role=='admin' and target.is_active and (changes.get('is_active') is False or changes.get('role','admin')!='admin')
    if removes_admin:
        remaining = db.scalar(select(func.count()).select_from(m.User).where(m.User.company_id==user.company_id,m.User.role=='admin',m.User.is_active.is_(True),m.User.id!=target.id))
        if not remaining: raise HTTPException(409,'At least one active administrator is required.')
    removes_pm = target.role=='pm' and target.is_active and (changes.get('is_active') is False or changes.get('role','pm')!='pm')
    if removes_pm:
        assigned = list(db.scalars(select(m.Project).join(m.ProjectMember).where(m.ProjectMember.user_id==target.id,m.Project.status=='active').order_by(m.Project.id).with_for_update()))
        for managed in assigned:
            others = db.scalar(select(func.count()).select_from(m.ProjectMember).join(m.User).where(m.ProjectMember.project_id==managed.id,m.User.id!=target.id,m.User.role=='pm',m.User.is_active.is_(True)))
            if not others:raise HTTPException(409,f'Assign another active PM to {managed.name} before deactivating or changing this project manager.')
    if 'full_name' in changes:
        changes['full_name'] = changes['full_name'].strip()
        if len(changes['full_name'])<2: raise HTTPException(422,'Full name must contain at least two characters.')
    if 'password' in changes:
        target.password_hash=hash_password(changes.pop('password'))
        target.token_version += 1
    if 'role' in changes or 'is_active' in changes:
        target.token_version += 1
    for key,value in changes.items(): setattr(target,key,value)
    log(db,user,'user_updated',details=target.username)
    db.commit()
    return v.user(db,target)
