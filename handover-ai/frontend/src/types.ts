export type Role = 'admin' | 'pm' | 'employee';
export interface User {
  id: number;
  username: string;
  full_name: string;
  role: Role;
  company_id: number;
  company_name?: string;
  is_active: boolean;
}
export interface Project {
  id: number;
  code: string;
  name: string;
  description: string;
  status: 'active' | 'archived';
  created_at: string;
  member_count: number;
  document_count: number;
}
export interface DocVersion {
  id: number;
  version: number;
  original_name: string;
  reason: string;
  uploaded_by: string;
  created_at: string;
  is_current: boolean;
  index_status: string;
}
export interface DocumentRecord {
  id: number;
  project_id: number;
  name: string;
  created_by: number;
  uploaded_by: string;
  created_at: string;
  current_version: number;
  index_status: string;
  index_error?: string | null;
  is_deleted: boolean;
  pending_request_id?: number | null;
  versions?: DocVersion[];
}
export interface Section {
  text: string;
  locator: string;
}
export interface Preview {
  name: string;
  version?: number;
  sections: Section[];
}
export interface ChangeRequest {
  id: number;
  project_id: number;
  project_name: string;
  document_id: number;
  document_name: string;
  kind: 'update' | 'delete';
  reason: string;
  base_version: number;
  status: 'pending' | 'approved' | 'rejected' | 'cancelled' | 'stale';
  requested_by: number;
  requester_name: string;
  created_at: string;
  reviewed_at?: string;
  reviewer_name?: string;
  review_note?: string;
}
export interface MeetingItem {
  kind: 'decision' | 'task' | 'risk';
  text: string;
  owner: string;
  due_date: string;
}
export interface Meeting {
  id: number;
  project_id: number;
  title: string;
  status: 'uploaded' | 'processing' | 'draft' | 'approved' | 'failed';
  created_by: number;
  uploader_name: string;
  created_at: string;
  transcript: string;
  items: MeetingItem[];
  error?: string | null;
  index_status?: string;
  index_error?: string | null;
}
export interface Citation {
  source_type: 'document' | 'meeting';
  source_id: number;
  revision: number;
  title: string;
  locator: string;
  excerpt: string;
}
export interface ChatMessage {
  id: number;
  role: 'user' | 'assistant';
  content: string;
  created_at: string;
  citations: Citation[];
}
export interface Chat {
  id: number;
  title: string;
  created_at: string;
  messages?: ChatMessage[];
}
export interface Summary {
  id: number;
  project_id: number;
  title: string;
  content: string;
  status: 'draft' | 'published';
  created_by: number;
  author_name: string;
  created_at: string;
  updated_at: string;
  citations: Citation[];
}
export interface Activity {
  id: number;
  action: string;
  actor_name: string;
  project_id?: number;
  project_name?: string;
  details: string;
  created_at: string;
}
export interface Notification {
  id: number;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
  project_id?: number;
  request_id?: number;
}
export interface Dashboard {
  project_count: number;
  document_count: number;
  pending_requests: number;
  meeting_count: number;
  recent_activity: Activity[];
  recent_documents: DocumentRecord[];
}
export interface Health {
  status: string;
  database: string;
  version: string;
  ai: Record<string, unknown>;
}
