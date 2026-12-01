import type { Meta, StoryObj } from "@storybook/react-vite";

import { Button } from "./Button";

const VARIANTS = ["primary", "secondary", "ghost", "danger"] as const;

function Gallery() {
  return (
    <div className="flex flex-col gap-6">
      {(["md", "sm"] as const).map((size) => (
        <section key={size} aria-label={`Size ${size}`} className="flex flex-col gap-3">
          {[
            { state: "Default", props: {} },
            { state: "Loading", props: { loading: true } },
            { state: "Disabled", props: { disabled: true } },
          ].map(({ state, props }) => (
            <div key={state} className="flex flex-wrap items-center gap-3">
              <span className="w-20 text-meta text-text-secondary">{state}</span>
              {VARIANTS.map((variant) => (
                <Button key={variant} variant={variant} size={size} {...props}>
                  {variant}
                </Button>
              ))}
            </div>
          ))}
        </section>
      ))}
    </div>
  );
}

const meta: Meta<typeof Gallery> = { title: "Foundations/Button", component: Gallery };
export default meta;

export const AllVariantsAndStates: StoryObj<typeof Gallery> = {};
