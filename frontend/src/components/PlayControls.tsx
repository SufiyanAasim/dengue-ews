import { useEffect } from "react";

export function PlayControls({
  step,
  maxStep,
  playing,
  onStepChange,
  onTogglePlay,
}: {
  step: number;
  maxStep: number;
  playing: boolean;
  onStepChange: (next: number) => void;
  onTogglePlay: () => void;
}) {
  useEffect(() => {
    if (!playing) return;
    const id = setInterval(() => {
      if (step >= maxStep) {
        onTogglePlay();
      } else {
        onStepChange(step + 1);
      }
    }, 550);
    return () => clearInterval(id);
  }, [playing, step, maxStep, onStepChange, onTogglePlay]);

  return (
    <div className="flex flex-wrap items-center gap-2 text-xs">
      <button
        type="button"
        onClick={() => onStepChange(Math.max(0, step - 1))}
        disabled={step <= 0}
        className="btn"
      >
        Prev Step
      </button>
      <button type="button" onClick={onTogglePlay} className="btn btn-primary min-w-[64px] justify-center">
        {playing ? "Pause" : "Play"}
      </button>
      <button
        type="button"
        onClick={() => onStepChange(Math.min(maxStep, step + 1))}
        disabled={step >= maxStep}
        className="btn"
      >
        Next Step
      </button>
      <button type="button" onClick={() => onStepChange(0)} className="btn">
        Reset
      </button>
      <span data-testid="play-step-label" className="ml-2 font-mono tabular-nums">
        Iteration {step + 1} / {maxStep + 1}
      </span>
    </div>
  );
}
