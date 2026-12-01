export interface SliderProps {
  id: string;
  value: number;
  min: number;
  max: number;
  step: number;
  onChange: (value: number) => void;
  describedBy?: string;
}

export function Slider({ id, value, min, max, step, onChange, describedBy }: SliderProps) {
  return (
    <div className="flex w-full max-w-sm items-center gap-3">
      <input
        id={id}
        type="range"
        value={value}
        min={min}
        max={max}
        step={step}
        aria-describedby={describedBy}
        onChange={(event) => onChange(Number(event.target.value))}
        className="h-2 w-full cursor-pointer accent-accent-strong"
      />
      <output htmlFor={id} className="w-12 text-right text-body tabular-nums">
        {value}
      </output>
    </div>
  );
}
