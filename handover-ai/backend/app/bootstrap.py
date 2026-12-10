"""Create the fresh schema and initial administrator (or explicit demonstration data)."""
import argparse
import getpass
import os
import sys
import uuid
from pathlib import Path
from sqlalchemy import inspect, select
from sqlalchemy.exc import SQLAlchemyError
from app.database import Base, engine, SessionLocal
from app.config import get_settings
from app.security import hash_password
from app import models as m

DEMO_PASSWORD='HandoverDemo!2026'


def initialize():
    get_settings().data_dir.mkdir(parents=True,exist_ok=True)
    tables=inspect(engine)
    if tables.has_table('users'):
        columns={c['name'] for c in tables.get_columns('users')}
        if not {'username','token_version','company_id'} <= columns:
            raise RuntimeError('This database contains the original schema. Create a NEW database (for example handover_ai_v2); do not overwrite the original data.')
    Base.metadata.create_all(engine)


def demo():
    with SessionLocal() as db:
        existing=db.scalar(select(m.User).where(m.User.username=='demo.admin'))
        if existing:
            print('Demo account already exists. Existing data and passwords have been preserved.')
            return
        if db.scalar(select(m.User.id).limit(1)):
            raise RuntimeError('Demo seeding is only allowed in an empty database. Use a separate demo database to preserve your real workspace.')
        company=m.Company(name='Handover Demo Company');db.add(company);db.flush()
        people={}
        for key,full_name,role in [('admin','Workspace Administrator','admin'),('pm','Ayesha Khan','pm'),('employee','Hassan Ali','employee')]:
            user=m.User(company_id=company.id,username=f'demo.{key}',full_name=full_name,role=role,password_hash=hash_password(DEMO_PASSWORD))
            db.add(user);db.flush();people[key]=user
        pm,employee=people['pm'],people['employee']
        projects=[]
        for code,title,description in [('PORTAL-01','Client Portal','A demonstration workspace for a customer portal handover.'),('TEAM-02','Team Onboarding','A demonstration workspace for joining a new project team.')]:
            p=m.Project(company_id=company.id,code=code,name=title,description=description,created_by=pm.id)
            db.add(p);db.flush();projects.append(p)
            for u in [pm,employee]:db.add(m.ProjectMember(project_id=p.id,user_id=u.id))
        folder=get_settings().data_dir/'uploads';folder.mkdir(parents=True,exist_ok=True)
        examples=[
            (projects[0],'Project-brief.txt',employee,'SAMPLE PROJECT BRIEF\nThe Client Portal allows customers to see project progress and upload review feedback.\nProject manager: Ayesha Khan.\nThe demonstration release target is 15 December 2026.\nThe current scope includes login, a document area, a project overview and an approval queue.\nThe staging environment is the place for acceptance testing. No production credentials are stored in this example.\n'),
            (projects[0],'Release-checklist.txt',employee,'SAMPLE RELEASE CHECKLIST\nBefore the handover, verify role permissions, test file upload, and check approval notifications.\nHassan Ali owns the upload and approval test cases.\nAyesha Khan reviews the final release checklist.\nOpen risk: confirm that the new team has the required PostgreSQL access.\n'),
            (projects[0],'API-notes.txt',pm,'SAMPLE TECHNICAL NOTES\nThe project uses React and TypeScript for the interface, FastAPI for application logic, and PostgreSQL for structured data.\nDocument update and deletion requests require a project manager decision.\nNew document uploads do not require prior approval.\nLocal models are served through Ollama; project knowledge is indexed in ChromaDB.\n'),
            (projects[1],'Onboarding-notes.txt',pm,'SAMPLE ONBOARDING NOTES\nAsk your project manager to add you to the correct workspace.\nRead the published handover summary, review the current documents and check the decisions from approved meetings.\nQuestions should cite the source they came from.\n')]
        for p,filename,owner,text in examples:
            relative=f'uploads/{uuid.uuid4().hex}.txt'
            (get_settings().data_dir/relative).write_text(text,encoding='utf-8')
            d=m.Document(project_id=p.id,name=filename,created_by=owner.id,current_version=1)
            db.add(d);db.flush()
            db.add(m.DocumentVersion(document_id=d.id,version=1,stored_path=relative,original_name=filename,
                                     uploaded_by=owner.id,sections=[{'text':text,'locator':'Section 1'}],index_status='pending'))
            db.add(m.Activity(company_id=company.id,actor_id=owner.id,project_id=p.id,action='document_uploaded',details=f'{filename} (sample data)'))
        db.add(m.Summary(project_id=projects[0].id,title='Example handover — start here',status='published',created_by=pm.id,
                         content='This is clearly labelled sample data for exploring Handover AI.\n\nRead the project brief, verify the release checklist, and use the document approval queue before applying updates. The release target and people in these examples are demonstration values. Replace these files with your actual project materials.'))
        for u in people.values():db.add(m.Notification(user_id=u.id,project_id=projects[0].id,title='Welcome to Handover AI',message='This workspace contains sample data. Try the document upload and approval workflow.'))
        db.commit()
    print('Created an isolated demonstration company, 3 users, 2 projects and 4 sample documents.')
    print('Usernames: demo.admin | demo.pm | demo.employee')
    print(f'Demonstration password (all three): {DEMO_PASSWORD}')
    print('Documents will be indexed when the configured local AI models are available. Change demo passwords before sharing this workspace.')


def create_admin(args):
    with SessionLocal() as db:
        if db.scalar(select(m.User.id).limit(1)):
            print('The database already has users. Manage accounts from the administrator UI; no existing account was changed.')
            return
        company_name=(args.company or input('Company name: ')).strip()
        username=(args.admin_username or input('Administrator username: ')).strip().lower()
        full_name=(args.admin_name or input('Administrator full name: ')).strip()
        password=args.admin_password or os.environ.get('HANDOVER_ADMIN_PASSWORD') or getpass.getpass('Administrator password (minimum 10 characters): ')
        from app.schemas import UserCreate
        validated=UserCreate(username=username,full_name=full_name,password=password,role='admin')
        if not company_name or len(company_name)>150:raise ValueError('Company name must contain 1 to 150 characters.')
        company=m.Company(name=company_name);db.add(company);db.flush()
        user=m.User(company_id=company.id,username=validated.username.lower(),full_name=validated.full_name,
                    password_hash=hash_password(validated.password),role='admin')
        db.add(user);db.commit()
        print(f'Created administrator {username}. Sign in and add your PM and employee accounts.')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--demo',action='store_true',help='Explicitly create sample accounts and documents in an empty database.')
    parser.add_argument('--init-only',action='store_true',help='Create schema without adding accounts.')
    parser.add_argument('--company')
    parser.add_argument('--admin-username')
    parser.add_argument('--admin-name')
    parser.add_argument('--admin-password',help='Prefer HANDOVER_ADMIN_PASSWORD or interactive input to avoid shell-history exposure.')
    args=parser.parse_args()
    try:
        initialize()
        if args.init_only:print('Fresh schema is ready. No accounts added.')
        elif args.demo:demo()
        else:create_admin(args)
    except (SQLAlchemyError,RuntimeError,ValueError) as exc:
        if isinstance(exc,SQLAlchemyError):print('Database setup failed. Check PostgreSQL is running and DATABASE_URL targets a new, accessible database.',file=sys.stderr)
        else:print(str(exc),file=sys.stderr)
        raise SystemExit(1)


if __name__=='__main__':main()
