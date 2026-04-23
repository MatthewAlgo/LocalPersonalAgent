import { useEffect } from "react";
import { useChatState } from "./useChatState";
import type { ChatController } from "./types";
import { Panel } from "../../shared/ui/Panel";

import ReactMarkdown from "react-markdown";

interface ChatPanelProps {
  controller?: ChatController;
}

export function ChatPanel({ controller }: ChatPanelProps) {
  const internalController = useChatState();
  const activeController = controller ?? internalController;
  const { state, canSubmit, setMessage, setWorkspacePath, submitMessage, resetChat, cleanup } = activeController;

  useEffect(() => cleanup, [cleanup]);

  return (
    <Panel
      title="Assistant Console"
      subtitle="Operator prompts, responses, and control surface"
      className="chat-panel"
      aria-label="Chat panel"
    >
      <header className="panel-header panel-subheader">
        <button type="button" className="button subtle" onClick={resetChat}>
          Reset
        </button>
      </header>

      <div className="chat-timeline" role="log" aria-live="polite" data-testid="chat-timeline">
        {state.timeline.length === 0 ? (
          <p className="muted">No messages yet.</p>
        ) : (
          state.timeline.map((item) => (
            <article key={item.id} className={`message ${item.role}`}>
              <p className="message-role">{item.role === "user" ? "You" : "Agent"}</p>
              <div className="markdown-content">
                <ReactMarkdown>{item.text}</ReactMarkdown>
              </div>
              {item.toolDetails ? (
                <details>
                  <summary>Tool output</summary>
                  <pre>{item.toolDetails}</pre>
                </details>
              ) : null}
            </article>
          ))
        )}
      </div>

      <div className="field-group">
        <label htmlFor="workspacePath">Workspace Path</label>
        <input
          id="workspacePath"
          value={state.workspacePath}
          onChange={(event) => setWorkspacePath(event.target.value)}
          placeholder="/Users/matthew/Projects/LocalPersonalAgent"
        />
      </div>

      <div className="field-group">
        <label htmlFor="message">Message</label>
        <textarea
          id="message"
          data-testid="chat-message"
          value={state.message}
          onChange={(event) => setMessage(event.target.value)}
          placeholder="Ask the local agent to inspect your project"
          rows={4}
        />
      </div>

      {state.error ? <p className="error-text">{state.error.message}</p> : null}

      <button
        type="button"
        data-testid="chat-send"
        className="button primary"
        disabled={!canSubmit}
        onClick={() => {
          void submitMessage();
        }}
      >
        {state.isSending ? "Sending..." : "Send"}
      </button>
    </Panel>
  );
}
