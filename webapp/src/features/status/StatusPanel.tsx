import { useStatusPolling } from "./useStatusPolling";
import { Panel } from "../../shared/ui/Panel";
import { LiveStreamIndicator } from "./LiveStreamIndicator";

function formatTimestamp(timestamp: string): string {
  const date = new Date(timestamp);
  if (Number.isNaN(date.getTime())) {
    return "Unknown";
  }
  return date.toLocaleTimeString();
}

export function StatusPanel() {
  const { health, tools, healthError, toolsError, loading } = useStatusPolling();

  return (
    <section className="status-grid" aria-label="Status overview">
      <Panel
        title="Service Health"
        subtitle="Current orchestrator and model runtime heartbeat"
        className="status-card"
        data-testid="status-health-card"
      >
        {loading && !health && !healthError ? <p className="muted">Loading health...</p> : null}
        {health ? (
          <>
            <p className="status-line">Service: {health.service}</p>
            <p className="status-line">Model: {health.model_name}</p>
            <p className="status-line">Timestamp: {formatTimestamp(health.timestamp)}</p>
            <p className="status-ok">OK: {String(health.ok)}</p>
          </>
        ) : null}
        {healthError ? <p className="error-text">{healthError.message}</p> : null}
      </Panel>

      <Panel
        title="MCP Tools"
        subtitle="Available tool providers discovered by orchestrator"
        className="status-card"
        data-testid="status-tools-card"
      >
        {loading && !tools && !toolsError ? <p className="muted">Loading tools...</p> : null}
        {tools ? (
          <>
            <p className="status-line">Count: {tools.tools.length}</p>
              <ul className="tool-list">
                {tools.tools.slice(0, 6).map((tool) => (
                  <li key={`${tool.server}-${tool.name}`}>{tool.server} / {tool.name}</li>
                ))}
              </ul>
              <p className="muted">Showing first 6 registered tools</p>
            </>
        ) : null}
        {toolsError ? <p className="error-text">{toolsError.message}</p> : null}
      </Panel>

      <Panel
        title="Live Stream"
        subtitle="Server-sent event channel state"
        className="status-card"
        data-testid="status-live-card"
      >
        <LiveStreamIndicator />
      </Panel>
    </section>
  );
}
