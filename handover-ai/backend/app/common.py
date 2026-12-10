"""Authorization and transaction helpers shared by route modules."""
from pathlib import Path
import logging
import re
import uuid
from fastapi import HTTPException, UploadFile
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app import models as m
from app.config import get_settings
from app.database import SessionLocal
from app.services.ai import AIError, get_ai
from app.services.extraction import extract_document

logger = logging.getLogger(__name__)
DOCUMENT_EXTENSIONS = {'.pdf', '.docx', '.xlsx', '.txt'}
AUDIO_EXTENSIONS = {'.wav', '.mp3', '.m4a', '.ogg', '.webm', '.flac'}


def roles(user: m.User, *allowed: str):
    if user.role not in allowed:
        raise HTTPException(403, 'Your role cannot perform this action.')


def project_ids(db: Session, user: m.User) -> list[int]:
    stmt = select(m.Project.id).where(m.Project.company_id == user.company_id)
    if user.role != 'admin':
        stmt = stmt.join(m.ProjectMember).where(m.ProjectMember.user_id == user.id)
    return list(db.scalars(stmt))


def project(db: Session, user: m.User, project_id: int, *, write=False, lock=False) -> m.Project:
    stmt = select(m.Project).where(m.Project.id == project_id, m.Project.company_id == user.company_id)
    if lock:
        stmt = stmt.with_for_update()
    p = db.scalar(stmt)
    if p is None:
        raise HTTPException(404, 'Project not found.')
    if user.role != 'admin' and not db.scalar(select(m.ProjectMember.id).where(m.ProjectMember.project_id == p.id, m.ProjectMember.user_id == user.id)):
        raise HTTPException(404, 'Project not found or you are not assigned to it.')
    if write and p.status != 'active':
        raise HTTPException(409, 'This project is archived. Restore it before changing its contents.')
    return p


def document(db: Session, user: m.User, doc_id: int, *, write=False, lock=False):
    stmt = select(m.Document).where(m.Document.id == doc_id)
    if lock:
        stmt = stmt.with_for_update()
    d = db.scalar(stmt)
    if d is None:
        raise HTTPException(404, 'Document not found.')
    p = project(db, user, d.project_id, write=write)
    if d.is_deleted:
        raise HTTPException(404, 'This document was deleted.')
    return d, p


def log(db: Session, user: m.User, action: str, p: m.Project | None = None, details: str = ''):
    db.add(m.Activity(company_id=user.company_id, actor_id=user.id, action=action,
                      project_id=p.id if p else None, details=details[:1000]))


def notify(db: Session, user_id: int, title: str, message: str, project_id=None, request_id=None):
    db.add(m.Notification(user_id=user_id, title=title[:150], message=message[:1000],
                          project_id=project_id, request_id=request_id))


def notify_pms(db: Session, p: m.Project, title: str, message: str, request_id=None, excluding=None):
    ids = db.scalars(select(m.User.id).join(m.ProjectMember).where(
        m.ProjectMember.project_id == p.id, m.User.company_id == p.company_id,
        m.User.role == 'pm', m.User.is_active.is_(True)))
    for uid in ids:
        if uid != excluding:
            notify(db, uid, title, message, p.id, request_id)


def name(db: Session, user_id: int | None):
    u = db.get(m.User, user_id) if user_id else None
    return u.full_name if u else 'System'


def safe_name(raw: str | None) -> str:
    if not raw:
        raise HTTPException(400, 'Choose a file with a name.')
    filename = raw.replace('\\', '/').split('/')[-1].strip()
    filename = re.sub(r'[\x00-\x1f\x7f]', '', filename)
    if not filename or len(filename) > 255:
        raise HTTPException(400, 'The filename must contain 1 to 255 characters.')
    return filename


def save_upload(file: UploadFile, *, audio=False):
    filename = safe_name(file.filename)
    suffix = Path(filename).suffix.lower()
    allowed = AUDIO_EXTENSIONS if audio else DOCUMENT_EXTENSIONS
    if suffix not in allowed:
        raise HTTPException(400, 'Supported files: ' + ', '.join(sorted(allowed)))
    folder = get_settings().data_dir / 'uploads'
    folder.mkdir(parents=True, exist_ok=True)
    relative = f'uploads/{uuid.uuid4().hex}{suffix}'
    path = get_settings().data_dir / relative
    limit = (100 if audio else 25) * 1024 * 1024
    size = 0
    try:
        with path.open('xb') as target:
            while chunk := file.file.read(1024 * 1024):
                size += len(chunk)
                if size > limit:
                    raise HTTPException(413, f'File exceeds the {limit // 1024 // 1024} MB limit.')
                target.write(chunk)
        if size == 0:
            raise HTTPException(400, 'The selected file is empty.')
        sections = [] if audio else extract_document(path)
        if not audio and not sections:
            raise ValueError('No readable text was found. For scanned PDFs, add an OCR text layer first.')
        return relative, filename, sections
    except HTTPException:
        path.unlink(missing_ok=True)
        raise
    except (ValueError, OSError) as exc:
        path.unlink(missing_ok=True)
        raise HTTPException(400, str(exc)[:500]) from exc
    except Exception as exc:
        path.unlink(missing_ok=True)
        logger.exception('Document extraction failed')
        raise HTTPException(400, 'The file could not be read. Check that it is a valid, unencrypted supported document.') from exc
    finally:
        file.file.close()


def cleanup_upload(relative: str | None):
    if relative:
        path = (get_settings().data_dir / relative).resolve()
        if path.is_relative_to(get_settings().data_dir):
            path.unlink(missing_ok=True)


def document_source(db: Session, d: m.Document, p: m.Project, v: m.DocumentVersion):
    return {'company_id': p.company_id, 'project_id': p.id, 'source_type': 'document',
            'source_id': d.id, 'revision': v.version, 'title': d.name, 'sections': v.sections}


def meeting_source(meeting: m.Meeting, p: m.Project):
    sections = [{'text': meeting.transcript, 'locator': 'Approved transcript'}]
    for i, item in enumerate(meeting.items, 1):
        text = f"{item.get('kind', 'task')}: {item.get('text', '')}"
        if item.get('owner'): text += f"; Owner: {item['owner']}"
        if item.get('due_date'): text += f"; Due: {item['due_date']}"
        sections.append({'text': text, 'locator': f'Approved item {i}'})
    return {'company_id': p.company_id, 'project_id': p.id, 'source_type': 'meeting',
            'source_id': meeting.id, 'revision': 1, 'title': meeting.title, 'sections': sections}


def current_sources(db: Session, p: m.Project):
    # SQL is authoritative. Never trust the vector store to decide visibility.
    pairs = db.execute(select(m.Document, m.DocumentVersion).join(
        m.DocumentVersion, (m.DocumentVersion.document_id == m.Document.id) &
        (m.DocumentVersion.version == m.Document.current_version)).where(
            m.Document.project_id == p.id, m.Document.is_deleted.is_(False))).all()
    sources = [document_source(db, d, p, v) for d, v in pairs]
    sources += [meeting_source(mt, p) for mt in db.scalars(select(m.Meeting).where(
        m.Meeting.project_id == p.id, m.Meeting.status == 'approved'))]
    return sources


def index_document(document_id: int, revision: int):
    """A failed index is retryable and never rolls back the authoritative upload."""
    with SessionLocal() as db:
        d = db.get(m.Document, document_id)
        if not d or d.is_deleted or d.current_version != revision:
            return
        v = db.scalar(select(m.DocumentVersion).where(m.DocumentVersion.document_id == d.id, m.DocumentVersion.version == revision))
        p = db.get(m.Project, d.project_id)
        try:
            get_ai().index_source(document_source(db, d, p, v))
            v.index_status, v.index_error = 'ready', ''
        except Exception as exc:
            logger.warning('Document index failed: %s', type(exc).__name__)
            v.index_status = 'failed'
            v.index_error = str(exc)[:900] if isinstance(exc, AIError) else 'Indexing failed. Check the backend log and retry after checking the local AI setup.'
        db.commit()


def index_meeting(meeting_id: int):
    with SessionLocal() as db:
        mt = db.get(m.Meeting, meeting_id)
        if not mt or mt.status != 'approved':
            return
        p = db.get(m.Project, mt.project_id)
        try:
            get_ai().index_source(meeting_source(mt, p))
            mt.index_status, mt.index_error = 'ready', ''
        except Exception as exc:
            mt.index_status = 'failed'
            mt.index_error = str(exc)[:900] if isinstance(exc, AIError) else 'Indexing failed. Check the local AI setup.'
        db.commit()
