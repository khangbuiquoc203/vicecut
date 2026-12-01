import type { Meta, StoryObj } from "@storybook/react-vite";
import { useState } from "react";

import { NumberField } from "./NumberField";
import { SegmentedControl } from "./SegmentedControl";
import { Select } from "./Select";
import { Slider } from "./Slider";
import { Switch } from "./Switch";
import { TagInput } from "./TagInput";
import { TextArea } from "./TextArea";
import { TextField } from "./TextField";

function Row({ label, htmlFor, children }: { label: string; htmlFor?: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={htmlFor} className="text-meta font-medium text-text-secondary">
        {label}
      </label>
      {children}
    </div>
  );
}

function Gallery() {
  const [score, setScore] = useState(7);
  const [slider, setSlider] = useState(0.6);
  const [on, setOn] = useState(true);
  const [tags, setTags] = useState(["#gaming", "#streamer"]);
  const [preset, setPreset] = useState("balanced");
  const [mode, setMode] = useState("dry_run");

  return (
    <div className="flex max-w-xl flex-col gap-6">
      <TextField label="Text field" placeholder="https://www.youtube.com/@channel" />
      <TextField label="Password field" type="password" defaultValue="secret" />
      <TextField label="Disabled field" disabled defaultValue="Read only" />
      <TextArea label="Text area" hint="42 / 2200" defaultValue="Nguồn: Mèo Lười Gaming #vn" />
      <Row label="Number with unit" htmlFor="sb-number">
        <NumberField id="sb-number" value={score} onChange={setScore} min={0} max={10} step={1} unit="points" />
      </Row>
      <Row label="Number, invalid" htmlFor="sb-number-bad">
        <NumberField id="sb-number-bad" value={99} onChange={setScore} min={0} max={10} invalid />
      </Row>
      <Row label="Slider" htmlFor="sb-slider">
        <Slider id="sb-slider" value={slider} onChange={setSlider} min={0} max={1} step={0.05} />
      </Row>
      <Row label="Switch on" htmlFor="sb-switch">
        <Switch id="sb-switch" checked={on} onChange={setOn} />
      </Row>
      <Row label="Switch off, disabled" htmlFor="sb-switch-off">
        <Switch id="sb-switch-off" checked={false} onChange={setOn} disabled />
      </Row>
      <Row label="Tags" htmlFor="sb-tags">
        <TagInput id="sb-tags" value={tags} onChange={setTags} placeholder="Add a tag" removeLabel={(tag) => `Remove ${tag}`} />
      </Row>
      <Row label="Select" htmlFor="sb-select">
        <Select
          id="sb-select"
          value={preset}
          onChange={setPreset}
          options={[
            { value: "cautious", label: "Cautious" },
            { value: "balanced", label: "Balanced" },
            { value: "aggressive", label: "Aggressive" },
          ]}
        />
      </Row>
      <SegmentedControl
        label="Publishing mode"
        value={mode}
        onChange={setMode}
        segments={[
          { value: "dry_run", label: "Dry run" },
          { value: "browser", label: "Browser" },
          { value: "official", label: "Official API", disabled: true },
        ]}
      />
    </div>
  );
}

const meta: Meta<typeof Gallery> = { title: "Foundations/Forms", component: Gallery };
export default meta;

export const AllControls: StoryObj<typeof Gallery> = {};
