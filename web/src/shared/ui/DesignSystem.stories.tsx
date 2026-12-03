import type { Meta, StoryObj } from "@storybook/react-vite";
import {
  Badge,
  Button,
  Callout,
  Card,
  DataList,
  Heading,
  Kbd,
  Progress,
  SegmentedControl,
  Select,
  Separator,
  Skeleton,
  Switch,
  Table,
  Tabs,
  Text,
  TextField,
} from "@radix-ui/themes";
import type { ReactNode } from "react";

import { ProgressBar } from "./ProgressBar";

/** ViceCut's design system on Radix Themes (ADR 0014): the palette, the type, the signature
 * and the components, as they look in the app. Switch the theme in the toolbar. */
function DesignSystem() {
  return (
    <div className="mx-auto flex max-w-content flex-col gap-10">
      <header className="flex flex-col gap-2">
        <Heading size="8">ViceCut design system</Heading>
        <Text color="gray">Radix's amber (the sun of the logo) with sand greys, Be Vietnam Pro and Source Serif.</Text>
      </header>
      <Palette />
      <Type />
      <Controls />
      <Data />
    </div>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-4">
      <Heading as="h2" size="5">
        {title}
      </Heading>
      {children}
    </section>
  );
}

const STEPS = Array.from({ length: 12 }, (_, i) => i + 1);

function Palette() {
  return (
    <Section title="Colour">
      {["amber", "sand"].map((scale) => (
        <div key={scale} className="flex flex-col gap-1">
          <Text size="1" color="gray">
            {scale === "amber" ? "Accent: Radix amber (steps 1–12)" : "Greys: Radix sand (steps 1–12)"}
          </Text>
          <div className="grid grid-cols-12 overflow-hidden rounded-md border border-border">
            {STEPS.map((step) => (
              <div key={step} className="h-10" style={{ backgroundColor: `var(--${scale}-${step})` }} />
            ))}
          </div>
        </div>
      ))}
      <div className="flex flex-col gap-1">
        <Text size="1" color="gray">
          Signature: the logo&apos;s sunset, only on progress
        </Text>
        <ProgressBar value={0.62} label="Example progress" />
      </div>
    </Section>
  );
}

function Type() {
  return (
    <Section title="Type">
      <Heading size="7">&quot;Tui hông sợ đâu mà&quot;: clip headline</Heading>
      <Text as="p" size="3">
        Body in Be Vietnam Pro, made for Vietnamese: dấu hỏi, dấu ngã, ư, ơ stay crisp at every size.
      </Text>
      <Text as="p" size="2" color="gray">
        Secondary text, for dates and channel names · 12/02, 08:14 PM
      </Text>
      <Text as="p" size="2">
        Shortcuts: <Kbd>A</Kbd> approve, <Kbd>R</Kbd> reject, <Kbd>N</Kbd> next clip
      </Text>
    </Section>
  );
}

function Controls() {
  return (
    <Section title="Controls">
      <div className="flex flex-wrap items-center gap-3">
        <Button>Approve clip</Button>
        <Button variant="soft" highContrast>
          Rewrite hook
        </Button>
        <Button variant="outline" color="gray">
          Reject
        </Button>
        <Button variant="ghost" color="gray">
          Cancel
        </Button>
        <Button variant="soft" color="red">
          Delete files
        </Button>
        <Button disabled>Posting…</Button>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Badge highContrast>Awaiting review</Badge>
        <Badge color="green" highContrast>
          Published
        </Badge>
        <Badge color="orange" highContrast>
          Paused
        </Badge>
        <Badge color="red" highContrast>
          Failed
        </Badge>
        <Badge color="gray" highContrast>
          Upload
        </Badge>
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        <label className="flex flex-col gap-1">
          <Text size="2" weight="medium">
            YouTube link
          </Text>
          <TextField.Root placeholder="https://www.youtube.com/watch?v=…" />
        </label>
        <div className="flex flex-col gap-1">
          <Text size="2" weight="medium" id="ds-sort">
            Sort videos
          </Text>
          <Select.Root defaultValue="views">
            <Select.Trigger aria-labelledby="ds-sort" />
            <Select.Content>
              <Select.Item value="views">Most watched per hour</Select.Item>
              <Select.Item value="new">Newest first</Select.Item>
            </Select.Content>
          </Select.Root>
        </div>
        <Text as="label" size="2" className="flex items-center gap-2">
          <Switch defaultChecked /> Pause posting
        </Text>
      </div>
      <SegmentedControl.Root defaultValue="all" aria-label="Video kind">
        <SegmentedControl.Item value="all">All</SegmentedControl.Item>
        <SegmentedControl.Item value="live">Live replays</SegmentedControl.Item>
        <SegmentedControl.Item value="uploads">Uploads</SegmentedControl.Item>
      </SegmentedControl.Root>
      <Callout.Root color="amber" highContrast>
        <Callout.Text>Posting is paused. Approved clips wait here and go out in order when you resume.</Callout.Text>
      </Callout.Root>
    </Section>
  );
}

function Data() {
  return (
    <Section title="Data">
      <Tabs.Root defaultValue="pending">
        <Tabs.List>
          <Tabs.Trigger value="pending">Awaiting review</Tabs.Trigger>
          <Tabs.Trigger value="approved">Approved</Tabs.Trigger>
          <Tabs.Trigger value="published">Published</Tabs.Trigger>
        </Tabs.List>
        <Tabs.Content value="pending" className="pt-3">
          <Text size="2" color="gray">Six clips are waiting for you.</Text>
        </Tabs.Content>
        <Tabs.Content value="approved" className="pt-3">
          <Text size="2" color="gray">Nothing approved yet.</Text>
        </Tabs.Content>
        <Tabs.Content value="published" className="pt-3">
          <Text size="2" color="gray">Nothing published yet.</Text>
        </Tabs.Content>
      </Tabs.Root>
      <Table.Root variant="surface">
        <Table.Header>
          <Table.Row>
            <Table.ColumnHeaderCell>Clip</Table.ColumnHeaderCell>
            <Table.ColumnHeaderCell>Channel</Table.ColumnHeaderCell>
            <Table.ColumnHeaderCell justify="end">AI score</Table.ColumnHeaderCell>
          </Table.Row>
        </Table.Header>
        <Table.Body>
          <Table.Row>
            <Table.RowHeaderCell>Khi donate 50 đồng mà streamer cảm động</Table.RowHeaderCell>
            <Table.Cell>Mèo Lười Gaming</Table.Cell>
            <Table.Cell justify="end">7/10</Table.Cell>
          </Table.Row>
          <Table.Row>
            <Table.RowHeaderCell>&quot;Người yêu tôi là cái bàn phím&quot;</Table.RowHeaderCell>
            <Table.Cell>Anh Ba Gaming</Table.Cell>
            <Table.Cell justify="end">6/10</Table.Cell>
          </Table.Row>
        </Table.Body>
      </Table.Root>
      <div className="grid gap-4 md:grid-cols-2">
        <Card size="2">
          <DataList.Root>
            <DataList.Item>
              <DataList.Label>Stage</DataList.Label>
              <DataList.Value>Downloading regions</DataList.Value>
            </DataList.Item>
            <DataList.Item>
              <DataList.Label>Progress</DataList.Label>
              <DataList.Value>41% · clip 1 of 4</DataList.Value>
            </DataList.Item>
          </DataList.Root>
          <Separator size="4" className="my-3" />
          <Progress value={41} aria-label="Scan progress" />
        </Card>
        <Card size="2" className="flex flex-col gap-2">
          <Skeleton className="h-4 w-3/5" />
          <Skeleton className="h-3 w-[90%]" />
          <Skeleton className="h-3 w-3/4" />
        </Card>
      </div>
    </Section>
  );
}

const meta = { title: "Design system/Overview", component: DesignSystem } satisfies Meta<typeof DesignSystem>;

export default meta;

export const Overview: StoryObj<typeof meta> = {};
