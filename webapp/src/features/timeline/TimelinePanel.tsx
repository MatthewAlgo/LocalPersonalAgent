import type { ChatTimelineItem } from "../chat/types";
import { Panel } from "../../shared/ui/Panel";

interface TimelinePanelProps {
  timeline: ChatTimelineItem[];
}

function formatTime(isoTime: string): string {
  const date = new Date(isoTime);
  if (Number.isNaN(date.getTime())) {
    return "Unknown";
  }
  return date.toLocaleTimeString();
}

export function TimelinePanel({ timeline }: TimelinePanelProps) {
  const reversed = [...timeline].reverse();

  return (
    <Panel
      title="Run Timeline"
      subtitle="Chronological execution trace with tool invocation context"
      className="timeline-panel"
      aria-label="Run timeline panel"
    >
      <div className="timeline-list" role="list">
        {reversed.length === 0 ? (
          <p className="muted">No execution events yet.</p>
        ) : (
          reversed.map((item) => (
            <article key={item.id} className={`timeline-item ${item.role}`} role="listitem">
              <header className="timeline-item-header">
                <p className="timeline-item-role">{item.role === "user" ? "Operator" : "Agent"}</p>
                <time className="timeline-item-time" dateTime={item.createdAt}>
                  {formatTime(item.createdAt)}
                </time>
              </header>

              <p className="timeline-item-text">{item.text}</p>

              {item.toolTrace ? (
                <div className="tool-trace">
                  <p className="tool-trace-title">Tool Trace</p>
                  <dl className="tool-trace-grid">
                    <div>
                      <dt>Server</dt>
                      <dd>{item.toolTrace.server}</dd>
                    </div>
                    <div>
                      <dt>Tool</dt>
                      <dd>{item.toolTrace.tool}</dd>
                    </div>
                    <div>
                      <dt>Workspace</dt>
                      <dd>{item.toolTrace.workspace_path}</dd>
                    </div>
                  </dl>
                  {item.toolDetails ? (
                    <details>
                      <summary>Result payload</summary>
                      <pre>{item.toolDetails}</pre>
                    </details>
                  ) : null}
                </div>
              ) : null}
            </article>
          ))
        )}
      </div>
    </Panel>
  );
}
