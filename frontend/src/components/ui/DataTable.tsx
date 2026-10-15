import React from 'react';

export interface Column<T> {
  key: string;
  header: string;
  render?: (row: T) => React.ReactNode;
  isNumeric?: boolean;
}

export interface DataTableProps<T> {
  columns: Column<T>[];
  data: T[];
  keyField: keyof T;
  className?: string;
}

/** Render structured tabular records with JetBrains Mono numbers and paper container. */
export function DataTable<T extends Record<string, unknown>>({
  columns,
  data,
  keyField,
  className = '',
}: DataTableProps<T>): React.ReactElement {
  // WHY: Numbers in data tables use JetBrains Mono for clean tabular figure alignment
  return (
    <div className={`w-full overflow-x-auto rounded-card border border-line bg-paper shadow-soft ${className}`}>
      <table className="w-full text-left text-sm font-sans border-collapse">
        <thead className="bg-oat border-b border-line text-xs uppercase font-medium text-moss-soft">
          <tr>
            {columns.map((col) => (
              <th
                key={col.key}
                className={`px-4 py-3 ${col.isNumeric ? 'text-right' : 'text-left'}`}
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {data.length === 0 ? (
            <tr>
              <td colSpan={columns.length} className="px-4 py-8 text-center text-moss-soft">
                No records found.
              </td>
            </tr>
          ) : (
            data.map((row) => (
              <tr key={String(row[keyField])} className="hover:bg-oat/50 transition-colors">
                {columns.map((col) => {
                  const val = row[col.key];
                  return (
                    <td
                      key={col.key}
                      className={`px-4 py-3 text-moss-ink ${
                        col.isNumeric ? 'text-right font-mono' : ''
                      }`}
                    >
                      {col.render ? col.render(row) : (val as React.ReactNode)}
                    </td>
                  );
                })}
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}

export default DataTable;
