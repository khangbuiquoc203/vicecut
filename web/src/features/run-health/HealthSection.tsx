import { HealthPanel } from "./HealthPanel";
import { useHealthRun } from "./useHealthRun";

/** Health report wired to the server: used by Settings > System and by the setup wizard. */
export function HealthSection() {
  const { report, run } = useHealthRun();
  return (
    <HealthPanel report={report.data} running={run.running} progress={run.progress} step={run.step} error={run.error} onRun={run.start} />
  );
}
