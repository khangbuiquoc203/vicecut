import type { Meta, StoryObj } from "@storybook/react-vite";

import { WizardStepper } from "./WizardStepper";

const STEPS = ["welcome", "system", "models", "publishing", "streamers", "test_run"];

const meta: Meta<typeof WizardStepper> = { title: "Features/Wizard stepper", component: WizardStepper };
export default meta;
type Story = StoryObj<typeof WizardStepper>;

export const FirstStep: Story = { args: { steps: STEPS, current: "welcome" } };
export const InTheMiddle: Story = { args: { steps: STEPS, current: "models" } };
export const LastStep: Story = { args: { steps: STEPS, current: "test_run" } };
