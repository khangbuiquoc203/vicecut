/** Where a step sits in the wizard, without trusting the server's order blindly. */
export function stepIndex(steps: readonly string[], step: string): number {
  return Math.max(0, steps.indexOf(step));
}

export function neighbour(steps: readonly string[], step: string, direction: 1 | -1): string {
  const target = steps[stepIndex(steps, step) + direction];
  return target ?? step;
}
