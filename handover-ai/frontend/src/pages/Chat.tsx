import { useEffect, useRef, useState } from 'react';
import { api, post, remove } from '../api';
import { useWorkspace } from '../context';
import { dateTime, useResource } from '../hooks';
import type { Chat as ChatRecord, ChatMessage } from '../types';
import { Icon } from '../components/Icon';
import { Citations } from '../components/DataViews';
import ProjectRequired from '../components/ProjectRequired';
import {
  Button,
  ConfirmDialog,
  ErrorBanner,
  IconButton,
  Loading,
  PageHeader,
  useAction,
  useToast,
} from '../components/UI';
const questions = [
  'What are the key decisions in this project?',
  'What should a new team member know first?',
  'Which tasks and risks still need attention?',
];
export default function Chat() {
  const { project, projectId } = useWorkspace();
  const threads = useResource(
    () =>
      projectId
        ? api<ChatRecord[]>(`/projects/${projectId}/chats`)
        : Promise.resolve<ChatRecord[]>([]),
    [projectId],
  );
  const [chatId, setChatId] = useState<number | null>(null),
    [deleting, setDeleting] = useState<ChatRecord | null>(null),
    [draft, setDraft] = useState(''),
    [sendingText, setSendingText] = useState('');
  const conversation = useResource(
    () =>
      chatId
        ? api<ChatRecord>(`/chats/${chatId}`)
        : Promise.resolve<ChatRecord>({
            id: 0,
            title: 'New conversation',
            created_at: '',
            messages: [],
          }),
    [chatId],
  );
  const action = useAction(),
    deleteAction = useAction(),
    toast = useToast();
  const activeProject = useRef(projectId);
  activeProject.current = projectId;
  const bottom = useRef<HTMLDivElement>(null);
  useEffect(() => {
    setChatId(null);
    setDraft('');
    setSendingText('');
    action.setError('');
  }, [projectId]);
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [conversation.data?.messages?.length, sendingText]);
  const messages = conversation.data?.messages || [];
  const send = () => {
    if (!draft.trim() || !projectId || action.busy) return;
    const content = draft.trim();
    const sourceProject = projectId;
    void action.run(async () => {
      let id = chatId;
      if (!id) {
        const chat = await post<ChatRecord>(`/projects/${projectId}/chats`, {
          title: content.slice(0, 80),
        });
        id = chat.id;
        if (activeProject.current !== sourceProject) return;
        setChatId(id);
        await threads.refresh();
      }
      setSendingText(content);
      try {
        await post<ChatMessage>(`/chats/${id}/messages`, { content });
        const chat = await api<ChatRecord>(`/chats/${id}`);
        if (activeProject.current === sourceProject) {
          conversation.setData(chat);
          setDraft('');
          await threads.refresh();
        }
      } finally {
        if (activeProject.current === sourceProject) setSendingText('');
      }
    });
  };
  return (
    <>
      <PageHeader
        eyebrow={project?.name || 'PROJECT ASSISTANT'}
        title="Ask Handover"
        description="Get answers grounded in current project documents and approved meetings."
      />
      <ProjectRequired>
        <div className="chat-workspace">
          <aside className="chat-sidebar">
            <Button
              icon="plus"
              variant="secondary"
              className="full-width"
              disabled={action.busy}
              onClick={() => {
                setChatId(null);
                setDraft('');
                action.setError('');
              }}
            >
              New conversation
            </Button>
            <span className="small-label">YOUR CONVERSATIONS</span>
            <ErrorBanner message={threads.error} retry={() => void threads.refresh()} />
            {threads.loading && !threads.data ? (
              <Loading label="Loading…" />
            ) : (
              <div className="chat-thread-list">
                {threads.data?.map((t) => (
                  <div className={`chat-thread ${t.id === chatId ? 'selected' : ''}`} key={t.id}>
                    <button
                      disabled={action.busy}
                      onClick={() => {
                        setChatId(t.id);
                        setDraft('');
                        action.setError('');
                      }}
                    >
                      <Icon name="chat" size={16} />
                      <span>{t.title}</span>
                    </button>
                    <IconButton
                      disabled={action.busy}
                      icon="trash"
                      label={`Delete conversation ${t.title}`}
                      onClick={() => setDeleting(t)}
                    />
                  </div>
                ))}
                {!threads.data?.length && (
                  <p className="thread-empty">
                    Your conversations will be saved here, just for you.
                  </p>
                )}
              </div>
            )}
            <div className="chat-source-note">
              <Icon name="shield" size={21} />
              <strong>Sources you can check</strong>
              <p>
                Current documents and approved meeting transcripts. Always review an answer's
                citations before relying on it.
              </p>
            </div>
          </aside>
          <section className="chat-panel">
            <div className="chat-panel-heading">
              <span className="assistant-avatar">
                <Icon name="spark" size={20} />
              </span>
              <div>
                <strong>
                  {chatId ? conversation.data?.title || 'Conversation' : 'Your project assistant'}
                </strong>
                <small>{project?.name} · Local AI</small>
              </div>
              <span className="grounded-label">
                <Icon name="link" size={13} />
                Source-backed
              </span>
            </div>
            <div className="chat-messages">
              <ErrorBanner message={conversation.error} retry={() => void conversation.refresh()} />
              {conversation.loading && chatId ? (
                <Loading label="Loading conversation…" />
              ) : messages.length ? (
                <>
                  {messages.map((message) => (
                    <article key={message.id} className={`message message-${message.role}`}>
                      <span
                        className={`message-avatar ${message.role === 'assistant' ? 'assistant-avatar' : 'user-avatar'}`}
                      >
                        <Icon name={message.role === 'assistant' ? 'spark' : 'users'} size={17} />
                      </span>
                      <div className="message-body">
                        <div className="message-meta">
                          <strong>{message.role === 'assistant' ? 'Handover AI' : 'You'}</strong>
                          <time>{dateTime(message.created_at)}</time>
                        </div>
                        <div className="message-text">{message.content}</div>
                        {message.role === 'assistant' && (
                          <Citations items={message.citations || []} />
                        )}
                      </div>
                    </article>
                  ))}
                </>
              ) : (
                <div className="chat-welcome">
                  <span className="chat-welcome-symbol">
                    <Icon name="spark" size={36} />
                  </span>
                  <h2>A question is a good place to start.</h2>
                  <p>Find the context you need without digging through every document.</p>
                  <div className="suggested-questions">
                    {questions.map((q) => (
                      <button disabled={action.busy} key={q} onClick={() => setDraft(q)}>
                        {q}
                        <Icon name="arrow" size={16} />
                      </button>
                    ))}
                  </div>
                </div>
              )}
              {sendingText && (
                <>
                  <article className="message message-user">
                    <span className="message-avatar user-avatar">
                      <Icon name="users" size={17} />
                    </span>
                    <div className="message-body">
                      <strong>You</strong>
                      <div className="message-text">{sendingText}</div>
                    </div>
                  </article>
                  <div className="thinking">
                    <span className="spinner tiny" />
                    Reading project sources and preparing an answer…
                  </div>
                </>
              )}
              <div ref={bottom} />
            </div>
            <div className="chat-compose-area">
              <ErrorBanner message={action.error} />
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  send();
                }}
                className="chat-compose"
              >
                <textarea
                  aria-label="Your question"
                  rows={2}
                  maxLength={4000}
                  value={draft}
                  disabled={action.busy}
                  onChange={(e) => setDraft(e.target.value)}
                  placeholder={`Ask about ${project?.name || 'this project'}…`}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                      e.preventDefault();
                      send();
                    }
                  }}
                />
                <button
                  type="submit"
                  className="send-button"
                  aria-label="Send question"
                  disabled={!draft.trim() || action.busy}
                >
                  {action.busy ? <span className="spinner tiny" /> : <Icon name="send" size={19} />}
                </button>
              </form>
              <p>
                AI can make mistakes. Check the sources.{' '}
                <span>Enter to send · Shift + Enter for a new line</span>
              </p>
            </div>
          </section>
        </div>
      </ProjectRequired>
      {deleting && (
        <ConfirmDialog
          title="Delete this conversation?"
          message="The conversation and its message history will be removed from your account. Project documents stay available."
          confirmLabel="Delete conversation"
          danger
          busy={deleteAction.busy}
          error={deleteAction.error}
          onClose={() => setDeleting(null)}
          onConfirm={() =>
            void deleteAction.run(async () => {
              await remove(`/chats/${deleting.id}`);
              if (chatId === deleting.id) setChatId(null);
              setDeleting(null);
              await threads.refresh();
              toast('Conversation deleted.');
            })
          }
        />
      )}
    </>
  );
}
