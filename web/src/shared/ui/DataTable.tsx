import { Table } from "@radix-ui/themes";
import type { ReactNode } from "react";

export interface Column<K extends string> {
  key: K;
  header: string;
  /** Numbers line up on the right. */
  align?: "start" | "end";
}

export interface Row<K extends string> {
  key: string;
  cells: Record<K, ReactNode>;
}

/** A table whose first column names the row (a row header, read out before the other cells). */
export function DataTable<K extends string>({ label, columns, rows }: { label: string; columns: readonly Column<K>[]; rows: readonly Row<K>[] }) {
  return (
    <Table.Root variant="surface">
      {/* The table's name; Radix puts its own props on the wrapper, not on the <table>. */}
      <caption className="sr-only">{label}</caption>
      <Table.Header>
        <Table.Row>
          {columns.map((column) => (
            <Table.ColumnHeaderCell key={column.key} justify={column.align}>
              {column.header}
            </Table.ColumnHeaderCell>
          ))}
        </Table.Row>
      </Table.Header>
      <Table.Body>
        {rows.map((row) => (
          <Table.Row key={row.key} align="center">
            {columns.map((column, index) =>
              index === 0 ? (
                <Table.RowHeaderCell key={column.key}>{row.cells[column.key]}</Table.RowHeaderCell>
              ) : (
                <Table.Cell key={column.key} justify={column.align}>
                  {row.cells[column.key]}
                </Table.Cell>
              ),
            )}
          </Table.Row>
        ))}
      </Table.Body>
    </Table.Root>
  );
}
