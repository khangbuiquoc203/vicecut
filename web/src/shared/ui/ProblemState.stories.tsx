import type { Meta, StoryObj } from "@storybook/react-vite";

import { Button } from "./Button";
import { ProblemState } from "./ProblemState";

const meta = {
  title: "Foundations/Problem pages",
  component: ProblemState,
  args: {
    title: "This page stopped working",
    body: "Something went wrong while showing it. Your clips and settings are safe; reloading usually fixes it.",
    detail: "What went wrong: Cannot read properties of undefined (reading 'items')",
    actions: <Button variant="primary">Reload the page</Button>,
  },
} satisfies Meta<typeof ProblemState>;

export default meta;

export const Crashed: StoryObj<typeof meta> = {};

export const NotFound: StoryObj<typeof meta> = {
  args: { title: "Page not found", body: "There is no page at this address. It may have moved, or the link has a typo.", detail: undefined },
};
