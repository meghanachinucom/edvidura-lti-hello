import type { ReactNode } from "react";

export interface Column<T> {
  key: string;
  header: string;
  cell: (row: T) => ReactNode;
}

/** Real <table> from 640px; below that each row becomes a labelled card ("Label: value"). */
export function DataTable<T>({
  caption,
  columns,
  rows,
  rowKey,
  empty,
}: {
  caption: string;
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  empty?: ReactNode;
}) {
  if (rows.length === 0 && empty) {
    return (
      <section aria-label={caption}>
        <p className="mb-2 font-medium text-ink">{caption}</p>
        {empty}
      </section>
    );
  }
  return (
    <div>
      <table className="hidden w-full border-separate border-spacing-0 overflow-hidden rounded-surface border border-border bg-surface text-left shadow-card tablet:table">
        <caption className="border-b border-border bg-surface px-4 py-3 text-left font-heading font-bold text-ink">
          {caption}
        </caption>
        <thead>
          <tr>
            {columns.map((c) => (
              <th
                key={c.key}
                scope="col"
                className="border-b border-border px-4 py-3 text-ink-muted"
              >
                {c.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="[&>tr:last-child>td]:border-b-0">
          {rows.map((r) => (
            <tr key={rowKey(r)} className="hover:bg-page-bg">
              {columns.map((c) => (
                <td key={c.key} className="border-b border-border px-4 py-3 align-top text-ink">
                  {c.cell(r)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <section aria-label={caption} className="tablet:hidden">
        <p className="mb-2 font-medium text-ink">{caption}</p>
        <ul className="space-y-3">
          {rows.map((r) => (
            <li
              key={rowKey(r)}
              className="rounded-surface border border-border bg-surface p-4 shadow-card"
            >
              <dl className="space-y-1">
                {columns.map((c) => (
                  <div key={c.key} className="flex flex-wrap gap-x-1">
                    <dt className="font-semibold text-ink-muted">{c.header}:</dt>
                    <dd className="min-w-0 text-ink">{c.cell(r)}</dd>
                  </div>
                ))}
              </dl>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
