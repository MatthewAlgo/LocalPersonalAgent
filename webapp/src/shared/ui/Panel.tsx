import type { HTMLAttributes, PropsWithChildren } from "react";

interface PanelProps extends PropsWithChildren, HTMLAttributes<HTMLElement> {
  title: string;
  subtitle?: string;
  className?: string;
}

export function Panel({ title, subtitle, className, children, ...rest }: PanelProps) {
  return (
    <section className={`panel ${className ?? ""}`.trim()} {...rest}>
      <header className="panel-header">
        <div>
          <h2 className="panel-title heading-font">{title}</h2>
          {subtitle ? <p className="panel-subtitle">{subtitle}</p> : null}
        </div>
      </header>
      {children}
    </section>
  );
}
