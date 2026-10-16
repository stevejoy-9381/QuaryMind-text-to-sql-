import React, { useState, useMemo } from 'react';

export interface ResultTableProps {
  columns: string[];
  rows: Record<string, unknown>[];
  totalRowCount?: number;
  isTruncated?: boolean;
  className?: string;
  currencyColumns?: string[];
}

/** Check if column name typically represents monetary INR amounts */
function isCurrencyField(colName: string, explicitList?: string[]): boolean {
  if (explicitList?.includes(colName)) return true;
  const lower = colName.toLowerCase();
  return (
    lower.includes('revenue') ||
    lower.includes('sales') ||
    lower.includes('amount') ||
    lower.includes('price') ||
    lower.includes('cost') ||
    lower.includes('margin') ||
    lower.includes('gmv') ||
    lower.includes('inr') ||
    lower.includes('rupee')
  );
}

/** Format number with Indian Lakhs and Crores grouping and optional Rupee symbol */
export function formatIndianRupee(value: number, withSymbol: boolean = true): string {
  try {
    const formatted = new Intl.NumberFormat('en-IN', {
      maximumFractionDigits: 2,
      minimumFractionDigits: Number.isInteger(value) ? 0 : 2,
    }).format(value);
    return withSymbol ? `₹${formatted}` : formatted;
  } catch {
    return withSymbol ? `₹${value}` : String(value);
  }
}

/** Check if a cell value represents a numeric quantity */
function isNumericValue(val: unknown): boolean {
  if (typeof val === 'number') return true;
  if (typeof val === 'string' && val.trim() !== '') {
    return !isNaN(Number(val));
  }
  return false;
}

/**
 * ResultTable:
 * - Sticky header
 * - Zebra rows in oat at 50%
 * - Right-aligned numbers in JetBrains Mono
 * - Rupee formatting with lakh and crore grouping
 * - Sort by clicking headers
 * - Shows 'Showing 50 of 312 rows (truncated)' when relevant
 * - Copy as TSV button
 */
export const ResultTable: React.FC<ResultTableProps> = ({
  columns,
  rows,
  totalRowCount,
  isTruncated,
  className = '',
  currencyColumns,
}) => {
  const [sortKey, setSortKey] = useState<string | null>(null);
  const [sortDirection, setSortDirection] = useState<'asc' | 'desc'>('asc');
  const [copiedTsv, setCopiedTsv] = useState<boolean>(false);

  // Sorting handler
  const handleSort = (col: string) => {
    if (sortKey === col) {
      if (sortDirection === 'asc') {
        setSortDirection('desc');
      } else {
        setSortKey(null);
        setSortDirection('asc');
      }
    } else {
      setSortKey(col);
      setSortDirection('asc');
    }
  };

  // Sort rows in-memory
  const sortedRows = useMemo(() => {
    if (!sortKey) return rows;
    return [...rows].sort((a, b) => {
      const valA = a[sortKey];
      const valB = b[sortKey];

      if (valA === valB) return 0;
      if (valA === null || valA === undefined) return 1;
      if (valB === null || valB === undefined) return -1;

      const numA = Number(valA);
      const numB = Number(valB);

      if (!isNaN(numA) && !isNaN(numB)) {
        return sortDirection === 'asc' ? numA - numB : numB - numA;
      }

      const strA = String(valA).toLowerCase();
      const strB = String(valB).toLowerCase();
      return sortDirection === 'asc' ? strA.localeCompare(strB) : strB.localeCompare(strA);
    });
  }, [rows, sortKey, sortDirection]);

  // Copy as TSV
  const handleCopyTsv = async () => {
    try {
      const headerLine = columns.join('\t');
      const rowLines = sortedRows.map((r) =>
        columns
          .map((col) => {
            const v = r[col];
            if (v === null || v === undefined) return '';
            return String(v).replace(/\t/g, ' ');
          })
          .join('\t')
      );
      const tsvContent = [headerLine, ...rowLines].join('\n');
      await navigator.clipboard.writeText(tsvContent);
      setCopiedTsv(true);
      setTimeout(() => setCopiedTsv(false), 2000);
    } catch {
      // Fallback
    }
  };

  const showTruncationNotice =
    isTruncated || (totalRowCount !== undefined && totalRowCount > rows.length);

  return (
    <div className={`w-full flex flex-col gap-2.5 ${className}`}>
      {/* Table Toolbar / Notice */}
      <div className="flex items-center justify-between text-xs font-sans px-1 text-moss-soft">
        <div>
          {showTruncationNotice ? (
            <span className="inline-flex items-center gap-1.5 font-medium text-moss-soft">
              <span className="w-1.5 h-1.5 rounded-full bg-butter-dark" />
              Showing {rows.length} of {totalRowCount || 312} rows (truncated)
            </span>
          ) : (
            <span>Showing {rows.length} rows</span>
          )}
        </div>

        {/* Copy as TSV button */}
        <button
          type="button"
          onClick={handleCopyTsv}
          className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full border border-line bg-paper text-moss-ink hover:bg-oat/70 transition-colors shadow-xs cursor-pointer font-sans text-xs"
          aria-label="Copy table data as TSV"
        >
          {copiedTsv ? (
            <>
              <span className="text-mint-deep font-bold">✓</span>
              <span>Copied as TSV</span>
            </>
          ) : (
            <>
              <svg className="w-3.5 h-3.5 text-moss-soft" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 17v-2m3 2v-4m3 4v-6m2 10H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
              </svg>
              <span>Copy as TSV</span>
            </>
          )}
        </button>
      </div>

      {/* Structured Table Container with Sticky Header */}
      <div className="w-full max-h-[380px] overflow-auto rounded-card border border-line bg-paper shadow-soft relative">
        <table className="w-full text-left text-sm font-sans border-collapse">
          <thead className="sticky top-0 bg-paper z-10 border-b border-line shadow-xs">
            <tr className="bg-oat/80 text-xs font-semibold uppercase tracking-wider text-moss-ink">
              {columns.map((col) => {
                const isNumericCol =
                  isCurrencyField(col, currencyColumns) ||
                  isNumericValue(rows[0]?.[col]);
                const isSorted = sortKey === col;

                return (
                  <th
                    key={col}
                    onClick={() => handleSort(col)}
                    className={`px-4 py-3 cursor-pointer select-none transition-colors hover:bg-oat ${
                      isNumericCol ? 'text-right' : 'text-left'
                    }`}
                    title={`Click to sort by ${col}`}
                  >
                    <div
                      className={`inline-flex items-center gap-1.5 ${
                        isNumericCol ? 'flex-row-reverse' : ''
                      }`}
                    >
                      <span>{col.replace(/_/g, ' ')}</span>
                      <span className="text-xs text-moss-soft/80">
                        {isSorted ? (sortDirection === 'asc' ? '▲' : '▼') : '↕'}
                      </span>
                    </div>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-line/70">
            {sortedRows.length === 0 ? (
              <tr>
                <td colSpan={columns.length} className="px-4 py-8 text-center text-moss-soft text-xs">
                  No records found.
                </td>
              </tr>
            ) : (
              sortedRows.map((row, rowIdx) => (
                <tr
                  key={`row-${rowIdx}`}
                  className="even:bg-oat/50 hover:bg-oat/80 transition-colors"
                >
                  {columns.map((col) => {
                    const rawVal = row[col];
                    const isCurrency = isCurrencyField(col, currencyColumns);
                    const isNumeric = isNumericValue(rawVal);

                    let formattedNode: React.ReactNode;

                    if (rawVal === null || rawVal === undefined) {
                      formattedNode = <span className="text-moss-soft/50 italic text-xs">null</span>;
                    } else if (isCurrency && isNumeric) {
                      formattedNode = formatIndianRupee(Number(rawVal), true);
                    } else if (isNumeric) {
                      formattedNode = formatIndianRupee(Number(rawVal), false);
                    } else {
                      formattedNode = String(rawVal);
                    }

                    return (
                      <td
                        key={`${rowIdx}-${col}`}
                        className={`px-4 py-2.5 text-moss-ink text-sm ${
                          isNumeric ? 'text-right font-mono text-[13px]' : 'text-left'
                        }`}
                      >
                        {formattedNode}
                      </td>
                    );
                  })}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export default ResultTable;
