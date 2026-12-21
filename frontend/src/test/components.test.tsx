import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import { KatexBlock } from "../components/KatexBlock";
import { PlayControls } from "../components/PlayControls";
import { EmptyState, EpistemicBar, ErrorState, LoadingState, RiskBadge } from "../components/StateViews";
import { useApiQuery } from "../hooks/useApi";

function HookHarness({ fn }: { fn: () => Promise<string> }) {
  const state = useApiQuery(fn, []);
  if (state.loading) return <div>loading</div>;
  if (state.error) return <div>err:{state.error.detail}</div>;
  return <div>ok:{state.data}</div>;
}

describe("StateViews & hooks", () => {
  it("renders LoadingState, EmptyState, EpistemicBar, and RiskBadge", () => {
    render(
      <div>
        <LoadingState label="Fetching..." />
        <EmptyState message="Nothing here" />
        <EpistemicBar />
        <RiskBadge level="Critical" />
      </div>,
    );
    expect(screen.getByText("Fetching...")).toBeInTheDocument();
    expect(screen.getByText("Nothing here")).toBeInTheDocument();
    expect(screen.getByText(/Mathematical Simulation/i)).toBeInTheDocument();
    expect(screen.getByText("Critical")).toBeInTheDocument();
  });

  it("renders ErrorState with requestId and triggers retry", () => {
    const onRetry = vi.fn();
    const err = new ApiError(422, "Validation Error", "Origin out of range", "req-123");
    render(<ErrorState error={err} onRetry={onRetry} />);

    expect(screen.getByRole("alert")).toHaveTextContent("Origin out of range");
    expect(screen.getByText(/req-123/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /retry/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("useApiQuery resolves data and catches errors", async () => {
    render(<HookHarness fn={() => Promise.resolve("42")} />);
    await waitFor(() => expect(screen.getByText("ok:42")).toBeInTheDocument());

    render(<HookHarness fn={() => Promise.reject(new ApiError(500, "Err", "Boom"))} />);
    await waitFor(() => expect(screen.getByText("err:Boom")).toBeInTheDocument());
  });

  it("PlayControls steps forward, backward, resets, and toggles play", () => {
    const onStepChange = vi.fn();
    const onTogglePlay = vi.fn();
    render(
      <PlayControls
        step={1}
        maxStep={4}
        playing={false}
        onStepChange={onStepChange}
        onTogglePlay={onTogglePlay}
      />,
    );
    expect(screen.getByTestId("play-step-label")).toHaveTextContent("Iteration 2 / 5");
    fireEvent.click(screen.getByRole("button", { name: "Next Step" }));
    expect(onStepChange).toHaveBeenCalledWith(2);
    fireEvent.click(screen.getByRole("button", { name: "Prev Step" }));
    expect(onStepChange).toHaveBeenCalledWith(0);
    fireEvent.click(screen.getByRole("button", { name: "Reset" }));
    expect(onStepChange).toHaveBeenCalledWith(0);
    fireEvent.click(screen.getByRole("button", { name: "Play" }));
    expect(onTogglePlay).toHaveBeenCalledTimes(1);
  });

  it("KatexBlock renders math markup", () => {
    const { container } = render(<KatexBlock tex={String.raw`x^2 + 1`} />);
    expect(container.querySelector(".katex")).toBeInTheDocument();
  });
});
