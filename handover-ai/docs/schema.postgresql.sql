-- Generated from app/models.py. Reference schema for a fresh PostgreSQL database.
-- Normal setup uses python -m app.bootstrap. This is not a migration for old data.

CREATE TABLE companies (
	id SERIAL NOT NULL, 
	name VARCHAR(150) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE users (
	id SERIAL NOT NULL, 
	company_id INTEGER NOT NULL, 
	username VARCHAR(80) NOT NULL, 
	full_name VARCHAR(120) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	role VARCHAR(20) NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	token_version INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT valid_user_role CHECK (role IN ('admin','pm','employee')), 
	FOREIGN KEY(company_id) REFERENCES companies (id)
);

CREATE UNIQUE INDEX ix_users_username ON users (username);

CREATE INDEX ix_users_company_id ON users (company_id);

CREATE TABLE projects (
	id SERIAL NOT NULL, 
	company_id INTEGER NOT NULL, 
	code VARCHAR(50) NOT NULL, 
	name VARCHAR(150) NOT NULL, 
	description TEXT NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	created_by INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_company_project_code UNIQUE (company_id, code), 
	CONSTRAINT valid_project_status CHECK (status IN ('active','archived')), 
	FOREIGN KEY(company_id) REFERENCES companies (id), 
	FOREIGN KEY(created_by) REFERENCES users (id)
);

CREATE INDEX ix_projects_company_id ON projects (company_id);

CREATE TABLE project_members (
	id SERIAL NOT NULL, 
	project_id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_project_member UNIQUE (project_id, user_id), 
	FOREIGN KEY(project_id) REFERENCES projects (id) ON DELETE CASCADE, 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_project_members_user_id ON project_members (user_id);

CREATE INDEX ix_project_members_project_id ON project_members (project_id);

CREATE TABLE documents (
	id SERIAL NOT NULL, 
	project_id INTEGER NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	created_by INTEGER NOT NULL, 
	current_version INTEGER NOT NULL, 
	is_deleted BOOLEAN NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_document_name UNIQUE (project_id, name), 
	FOREIGN KEY(project_id) REFERENCES projects (id), 
	FOREIGN KEY(created_by) REFERENCES users (id)
);

CREATE INDEX ix_documents_project_id ON documents (project_id);

CREATE TABLE meetings (
	id SERIAL NOT NULL, 
	project_id INTEGER NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	stored_path VARCHAR(300) NOT NULL, 
	original_name VARCHAR(255) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	created_by INTEGER NOT NULL, 
	transcript TEXT NOT NULL, 
	items JSON NOT NULL, 
	error VARCHAR(1000) NOT NULL, 
	index_status VARCHAR(20) NOT NULL, 
	index_error VARCHAR(1000) NOT NULL, 
	approved_by INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT valid_meeting_status CHECK (status IN ('uploaded','processing','draft','approved','failed')), 
	FOREIGN KEY(project_id) REFERENCES projects (id), 
	FOREIGN KEY(created_by) REFERENCES users (id), 
	FOREIGN KEY(approved_by) REFERENCES users (id)
);

CREATE INDEX ix_meetings_project_id ON meetings (project_id);

CREATE TABLE chats (
	id SERIAL NOT NULL, 
	project_id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(project_id) REFERENCES projects (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_chats_user_id ON chats (user_id);

CREATE INDEX ix_chats_project_id ON chats (project_id);

CREATE TABLE summaries (
	id SERIAL NOT NULL, 
	project_id INTEGER NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	content TEXT NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	created_by INTEGER NOT NULL, 
	citations JSON NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT valid_summary_status CHECK (status IN ('draft','published')), 
	FOREIGN KEY(project_id) REFERENCES projects (id), 
	FOREIGN KEY(created_by) REFERENCES users (id)
);

CREATE INDEX ix_summaries_project_id ON summaries (project_id);

CREATE TABLE activity (
	id SERIAL NOT NULL, 
	company_id INTEGER NOT NULL, 
	actor_id INTEGER NOT NULL, 
	project_id INTEGER, 
	action VARCHAR(80) NOT NULL, 
	details VARCHAR(1000) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(company_id) REFERENCES companies (id), 
	FOREIGN KEY(actor_id) REFERENCES users (id), 
	FOREIGN KEY(project_id) REFERENCES projects (id)
);

CREATE INDEX ix_activity_company_id ON activity (company_id);

CREATE INDEX ix_activity_project_id ON activity (project_id);

CREATE INDEX ix_activity_created_at ON activity (created_at);

CREATE TABLE document_versions (
	id SERIAL NOT NULL, 
	document_id INTEGER NOT NULL, 
	version INTEGER NOT NULL, 
	stored_path VARCHAR(300) NOT NULL, 
	original_name VARCHAR(255) NOT NULL, 
	reason VARCHAR(1000) NOT NULL, 
	uploaded_by INTEGER NOT NULL, 
	sections JSON NOT NULL, 
	index_status VARCHAR(20) NOT NULL, 
	index_error VARCHAR(1000) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_document_version UNIQUE (document_id, version), 
	FOREIGN KEY(document_id) REFERENCES documents (id), 
	FOREIGN KEY(uploaded_by) REFERENCES users (id)
);

CREATE INDEX ix_document_versions_document_id ON document_versions (document_id);

CREATE TABLE document_requests (
	id SERIAL NOT NULL, 
	document_id INTEGER NOT NULL, 
	project_id INTEGER NOT NULL, 
	kind VARCHAR(20) NOT NULL, 
	reason VARCHAR(1000) NOT NULL, 
	base_version INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	requested_by INTEGER NOT NULL, 
	stored_path VARCHAR(300), 
	original_name VARCHAR(255), 
	sections JSON NOT NULL, 
	reviewed_by INTEGER, 
	review_note VARCHAR(1000) NOT NULL, 
	reviewed_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT valid_request_kind CHECK (kind IN ('update','delete')), 
	CONSTRAINT valid_request_status CHECK (status IN ('pending','approved','rejected','cancelled','stale')), 
	FOREIGN KEY(document_id) REFERENCES documents (id), 
	FOREIGN KEY(project_id) REFERENCES projects (id), 
	FOREIGN KEY(requested_by) REFERENCES users (id), 
	FOREIGN KEY(reviewed_by) REFERENCES users (id)
);

CREATE UNIQUE INDEX uq_one_pending_document_request ON document_requests (document_id) WHERE status = 'pending';

CREATE INDEX ix_document_requests_document_id ON document_requests (document_id);

CREATE INDEX ix_document_requests_project_id ON document_requests (project_id);

CREATE TABLE chat_messages (
	id SERIAL NOT NULL, 
	chat_id INTEGER NOT NULL, 
	role VARCHAR(20) NOT NULL, 
	content TEXT NOT NULL, 
	citations JSON NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(chat_id) REFERENCES chats (id) ON DELETE CASCADE
);

CREATE INDEX ix_chat_messages_chat_id ON chat_messages (chat_id);

CREATE TABLE notifications (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	project_id INTEGER, 
	request_id INTEGER, 
	title VARCHAR(150) NOT NULL, 
	message VARCHAR(1000) NOT NULL, 
	is_read BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(project_id) REFERENCES projects (id), 
	FOREIGN KEY(request_id) REFERENCES document_requests (id)
);

CREATE INDEX ix_notifications_user_id ON notifications (user_id);
