import { ChatPanel, useChatState } from "../features/chat";
import { StatusPanel } from "../features/status";
import { TimelinePanel } from "../features/timeline";

function currentDateLabel(): string {
  return new Intl.DateTimeFormat(undefined, {
    weekday: "long",
    month: "long",
    day: "numeric",
  }).format(new Date());
}

export function AppShell() {
  const chatController = useChatState();

  return (
    <div className="app-root">
      <header className="app-header heading-font" role="banner">
        <div className="header-content">
          <p className="eyebrow">LocalPersonalAgent</p>
          <h1>Command Center</h1>
          <p className="header-subtitle">{currentDateLabel()} · Local execution intelligence</p>
        </div>
        <div className="header-badge" aria-label="Design mode">
          Elegant Ops
        </div>
      </header>

      <main className="app-main" role="main">
        <StatusPanel />

        <section className="panel-grid">
          <TimelinePanel timeline={chatController.state.timeline} />
          <ChatPanel controller={chatController} />
        </section>
      </main>
    </div>
  );
}
