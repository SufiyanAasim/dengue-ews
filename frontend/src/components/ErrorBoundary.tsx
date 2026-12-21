import { Component, type ErrorInfo, type ReactNode } from "react";

interface Props {
  children: ReactNode;
  /** Changing this value (for example the route path) clears a caught error. */
  resetKey?: string;
}

interface State {
  error: Error | null;
}

/** Keeps the navigation usable when one page throws while rendering. */
export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidUpdate(prev: Props) {
    if (prev.resetKey !== this.props.resetKey && this.state.error) this.setState({ error: null });
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Page render failed", error, info.componentStack);
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div role="alert" className="callout callout-critical space-y-2 text-sm">
        <div className="font-semibold text-critical">This page could not be shown</div>
        <p className="text-xs text-ink-soft">
          The server may be running an older version of the API. Reload the page, or open another page from
          the menu.
        </p>
        <pre className="text-xs font-mono whitespace-pre-wrap text-ink-soft">{this.state.error.message}</pre>
        <button type="button" onClick={() => this.setState({ error: null })} className="btn">
          Try again
        </button>
      </div>
    );
  }
}
