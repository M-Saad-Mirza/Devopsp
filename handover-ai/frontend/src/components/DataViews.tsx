import { useState } from 'react';
import { api } from '../api';
import { useResource, dateTime, humanize } from '../hooks';
import type { Activity, Citation, Meeting, Preview } from '../types';
import { Icon } from './Icon';
import { Badge, ErrorBanner, Loading, Modal } from './UI';
export function ActivityList({ items }: { items: Activity[] }) {
  return (
    <div className="activity-list">
      {items.map((item) => (
        <div className="activity-item" key={item.id}>
          <span className="activity-symbol">
            <Icon
              name={
                item.action.includes('document')
                  ? 'file'
                  : item.action.includes('meeting')
                    ? 'mic'
                    : item.action.includes('request')
                      ? 'approval'
                      : 'activity'
              }
              size={16}
            />
          </span>
          <div>
            <strong>{humanize(item.action)}</strong>
            <p>{item.details}</p>
            <small>
              {item.actor_name}
              {item.project_name ? ` · ${item.project_name}` : ''}
            </small>
          </div>
          <time>{dateTime(item.created_at)}</time>
        </div>
      ))}
    </div>
  );
}
export function PreviewSections({ preview }: { preview: Preview }) {
  return (
    <div className="preview-sections">
      {preview.sections.map((section, index) => (
        <section className="preview-section" key={`${section.locator}-${index}`}>
          <span className="section-locator">{section.locator || `Section ${index + 1}`}</span>
          <pre>{section.text}</pre>
        </section>
      ))}
    </div>
  );
}
export function SourcePreview({ source, onClose }: { source: Citation; onClose: () => void }) {
  const resource = useResource(
    () =>
      source.source_type === 'document'
        ? api<Preview>(`/documents/${source.source_id}/versions/${source.revision}/preview`)
        : api<Meeting>(`/meetings/${source.source_id}`).then((m) => ({
            name: m.title,
            sections: [{ text: m.transcript, locator: 'Approved meeting transcript' }],
          })),
    [source.source_id, source.source_type, source.revision],
  );
  return (
    <Modal title={source.title || 'Source'} onClose={onClose} wide>
      <div className="source-meta">
        <Badge value={source.source_type} />
        <span>{source.locator}</span>
        {source.source_type === 'document' && <span>Version {source.revision}</span>}
      </div>
      <ErrorBanner message={resource.error} retry={() => void resource.refresh()} />
      {resource.loading ? (
        <Loading label="Opening the source…" />
      ) : (
        resource.data && <PreviewSections preview={resource.data} />
      )}
    </Modal>
  );
}
export function Citations({ items }: { items: Citation[] }) {
  const [selected, setSelected] = useState<Citation | null>(null);
  if (!items?.length) return null;
  return (
    <div className="citations">
      <span className="citation-label">
        <Icon name="link" size={13} /> SOURCES
      </span>
      <div className="citation-grid">
        {items.map((c, i) => (
          <button
            type="button"
            className="citation"
            key={`${c.source_type}-${c.source_id}-${i}`}
            onClick={() => setSelected(c)}
          >
            <span className="citation-number">{i + 1}</span>
            <div>
              <strong>{c.title}</strong>
              <small>
                {c.locator || c.source_type}
                {c.source_type === 'document' ? ` · v${c.revision}` : ''}
              </small>
            </div>
            <Icon name="chevron" size={15} />
          </button>
        ))}
      </div>
      {selected && <SourcePreview source={selected} onClose={() => setSelected(null)} />}
    </div>
  );
}
