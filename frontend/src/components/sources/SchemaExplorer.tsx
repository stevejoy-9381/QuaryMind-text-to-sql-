import React, { useState } from 'react';
import type { DataSourceDetail, DraftGlossary, ColumnMetadata } from './types';
import { apiPut } from '../../lib/api';

export interface SchemaExplorerProps {
  datasourceDetail: DataSourceDetail;
  isAdmin: boolean;
  onGlossaryUpdated?: (updatedDetail: DataSourceDetail) => void;
  className?: string;
}

/**
 * SchemaExplorer:
 * - Left tree of tables with column count badges and search
 * - Right panel with columns, data types, descriptions, and sample values
 * - Admins can edit table and column descriptions inline (persisted to PUT /datasources/{id}/glossary)
 */
export const SchemaExplorer: React.FC<SchemaExplorerProps> = ({
  datasourceDetail,
  isAdmin,
  onGlossaryUpdated,
  className = '',
}) => {
  const schemaTables = datasourceDetail.schema_metadata?.tables || {};
  const tableNames = Object.keys(schemaTables);

  const [selectedTable, setSelectedTable] = useState<string>(tableNames[0] || '');
  const [tableSearch, setTableSearch] = useState<string>('');

  // Editing state for Table description
  const [editingTableDesc, setEditingTableDesc] = useState<boolean>(false);
  const [tableDescValue, setTableDescValue] = useState<string>('');

  // Editing state for Column description
  const [editingColName, setEditingColName] = useState<string | null>(null);
  const [colDescValue, setColDescValue] = useState<string>('');
  const [savingGlossary, setSavingGlossary] = useState<boolean>(false);

  // Active table metadata
  const currentTableMeta = schemaTables[selectedTable];
  const draftGlossary: DraftGlossary = datasourceDetail.draft_glossary || { tables: {} };
  const currentGlossaryTable = draftGlossary.tables?.[selectedTable];

  // Filtered tables for tree
  const filteredTables = tableNames.filter((t) =>
    t.toLowerCase().includes(tableSearch.toLowerCase())
  );

  // Save table description to glossary
  const handleSaveTableDesc = async () => {
    if (!isAdmin || savingGlossary) return;
    setSavingGlossary(true);

    const updatedGlossary: DraftGlossary = {
      tables: {
        ...draftGlossary.tables,
        [selectedTable]: {
          description: tableDescValue.trim(),
          columns: currentGlossaryTable?.columns || {},
        },
      },
    };

    try {
      const res = await apiPut<DataSourceDetail>(`/datasources/${datasourceDetail.id}/glossary`, {
        draft_glossary: updatedGlossary,
      });
      setEditingTableDesc(false);
      if (onGlossaryUpdated) onGlossaryUpdated(res);
    } catch (err) {
      console.error('Failed to update table description:', err);
    } finally {
      setSavingGlossary(false);
    }
  };

  // Save column description to glossary
  const handleSaveColDesc = async (colName: string) => {
    if (!isAdmin || savingGlossary) return;
    setSavingGlossary(true);

    const currentCols = currentGlossaryTable?.columns || {};
    const existingCol = currentCols[colName] || { description: '', data_type: '' };

    const updatedGlossary: DraftGlossary = {
      tables: {
        ...draftGlossary.tables,
        [selectedTable]: {
          description: currentGlossaryTable?.description || '',
          columns: {
            ...currentCols,
            [colName]: {
              ...existingCol,
              description: colDescValue.trim(),
            },
          },
        },
      },
    };

    try {
      const res = await apiPut<DataSourceDetail>(`/datasources/${datasourceDetail.id}/glossary`, {
        draft_glossary: updatedGlossary,
      });
      setEditingColName(null);
      if (onGlossaryUpdated) onGlossaryUpdated(res);
    } catch (err) {
      console.error('Failed to update column description:', err);
    } finally {
      setSavingGlossary(false);
    }
  };

  const startEditTableDesc = () => {
    setTableDescValue(currentGlossaryTable?.description || '');
    setEditingTableDesc(true);
  };

  const startEditColDesc = (colName: string, currentDesc: string) => {
    setColDescValue(currentDesc || '');
    setEditingColName(colName);
  };

  return (
    <div className={`bg-paper border border-line rounded-2xl shadow-soft overflow-hidden flex flex-col md:flex-row min-h-[520px] ${className}`}>
      {/* LEFT: Tree of Tables (Width ~260px) */}
      <div className="w-full md:w-64 border-b md:border-b-0 md:border-r border-line bg-oat/30 flex flex-col shrink-0">
        <div className="p-3.5 border-b border-line bg-paper/60">
          <span className="text-[11px] font-mono font-semibold uppercase tracking-wider text-moss-soft block mb-2">
            Tables ({tableNames.length})
          </span>
          <input
            type="text"
            value={tableSearch}
            onChange={(e) => setTableSearch(e.target.value)}
            placeholder="Filter tables..."
            className="w-full px-3 py-1.5 text-xs font-sans bg-paper border border-line rounded-lg focus:outline-none focus:border-moss-soft"
          />
        </div>

        <div className="flex-1 overflow-y-auto p-2 space-y-1 max-h-60 md:max-h-none">
          {filteredTables.length === 0 ? (
            <div className="p-4 text-center text-xs text-moss-soft">
              No matching tables found.
            </div>
          ) : (
            filteredTables.map((tName) => {
              const isSelected = selectedTable === tName;
              const colCount = schemaTables[tName]?.columns?.length || 0;
              const hasDesc = !!draftGlossary.tables?.[tName]?.description;

              return (
                <button
                  key={tName}
                  type="button"
                  onClick={() => {
                    setSelectedTable(tName);
                    setEditingTableDesc(false);
                    setEditingColName(null);
                  }}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-left text-xs font-sans transition-colors cursor-pointer ${
                    isSelected
                      ? 'bg-moss-ink text-oat font-medium shadow-xs'
                      : 'text-moss-ink hover:bg-oat/80'
                  }`}
                >
                  <div className="flex items-center gap-2 truncate">
                    <svg className={`w-3.5 h-3.5 shrink-0 ${isSelected ? 'text-oat' : 'text-moss-soft'}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M3 10h18M3 14h18m-9-4v8m-7 4h14a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
                    </svg>
                    <span className="truncate">{tName}</span>
                  </div>

                  <span
                    className={`text-[10px] font-mono px-1.5 py-0.5 rounded-full ${
                      isSelected ? 'bg-paper/20 text-oat' : 'bg-oat text-moss-soft'
                    }`}
                  >
                    {colCount}
                  </span>
                </button>
              );
            })
          )}
        </div>
      </div>

      {/* RIGHT PANEL: Columns, Data Types, Descriptions, Sample Values */}
      <div className="flex-1 flex flex-col p-6 overflow-y-auto space-y-6">
        {/* Table Header and Editable Description */}
        <div className="space-y-3 pb-4 border-b border-line">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <span className="w-2.5 h-2.5 rounded-full bg-mint-deep" />
              <h2 className="font-heading text-2xl text-moss-ink font-normal">
                {selectedTable}
              </h2>
              <span className="font-mono text-xs text-moss-soft bg-oat px-2.5 py-0.5 rounded-full border border-line">
                table
              </span>
            </div>

            {isAdmin && !editingTableDesc && (
              <button
                type="button"
                onClick={startEditTableDesc}
                className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full border border-line bg-paper hover:bg-oat text-xs font-sans text-moss-ink transition-colors cursor-pointer"
              >
                <span>Edit table description</span>
                <svg className="w-3.5 h-3.5 text-moss-soft" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" />
                </svg>
              </button>
            )}
          </div>

          {/* Table Description Inline Editor */}
          {editingTableDesc ? (
            <div className="flex flex-col gap-2 p-3 bg-oat/50 rounded-xl border border-line">
              <textarea
                value={tableDescValue}
                onChange={(e) => setTableDescValue(e.target.value)}
                placeholder="Enter business description for this table..."
                rows={2}
                className="w-full p-2.5 bg-paper border border-line rounded-lg text-xs font-sans text-moss-ink focus:outline-none focus:border-moss-soft leading-relaxed"
              />
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setEditingTableDesc(false)}
                  className="px-3 py-1 rounded-full text-xs font-sans text-moss-soft hover:bg-paper"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={handleSaveTableDesc}
                  disabled={savingGlossary}
                  className="px-3.5 py-1 rounded-full bg-moss-ink text-oat text-xs font-sans font-medium hover:bg-moss-ink/90 transition-colors"
                >
                  {savingGlossary ? 'Saving...' : 'Save description'}
                </button>
              </div>
            </div>
          ) : (
            <p className="text-xs sm:text-sm font-sans text-moss-soft leading-relaxed">
              {currentGlossaryTable?.description || (
                <span className="italic text-moss-soft/60">
                  No table description recorded. {isAdmin ? 'Click "Edit table description" to fill it.' : ''}
                </span>
              )}
            </p>
          )}

          {/* Keys Summary */}
          {currentTableMeta?.primary_keys && currentTableMeta.primary_keys.length > 0 && (
            <div className="flex items-center gap-2 text-xs font-sans text-moss-soft">
              <span className="font-semibold text-moss-ink">Primary Key:</span>
              <span className="font-mono bg-oat px-2 py-0.5 rounded text-[11px] text-moss-ink border border-line">
                {currentTableMeta.primary_keys.join(', ')}
              </span>
            </div>
          )}
        </div>

        {/* Columns Explorer Table */}
        <div className="space-y-3">
          <h3 className="font-sans text-sm font-semibold uppercase tracking-wider text-moss-soft text-[11px]">
            Columns ({currentTableMeta?.columns?.length || 0})
          </h3>

          <div className="rounded-xl border border-line overflow-hidden bg-paper shadow-soft">
            <table className="w-full text-left text-xs font-sans border-collapse">
              <thead>
                <tr className="bg-oat/70 border-b border-line text-[11px] font-semibold uppercase tracking-wider text-moss-ink">
                  <th className="px-4 py-2.5 w-1/4">Column</th>
                  <th className="px-4 py-2.5 w-1/5">Type</th>
                  <th className="px-4 py-2.5 w-2/5">Description</th>
                  <th className="px-4 py-2.5 w-1/5">Sample Values</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line/60">
                {!currentTableMeta?.columns || currentTableMeta.columns.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="px-4 py-6 text-center text-moss-soft">
                      No columns found for table {selectedTable}.
                    </td>
                  </tr>
                ) : (
                  currentTableMeta.columns.map((col: ColumnMetadata) => {
                    const isPk = currentTableMeta.primary_keys?.includes(col.name);
                    const fkRef = currentTableMeta.foreign_keys?.find((f) => f.column === col.name);
                    const glossaryCol = currentGlossaryTable?.columns?.[col.name];
                    const colDescription = glossaryCol?.description || '';
                    const sampleVals = glossaryCol?.sample_values || [];
                    const isEditingThisCol = editingColName === col.name;

                    return (
                      <tr key={col.name} className="hover:bg-oat/30 transition-colors">
                        {/* Column Name with PK/FK Badges */}
                        <td className="px-4 py-3 align-top">
                          <div className="flex items-center gap-1.5">
                            <span className="font-mono font-medium text-moss-ink text-xs">
                              {col.name}
                            </span>
                            {isPk && (
                              <span className="px-1.5 py-0.2 rounded bg-butter text-warning font-mono text-[9px] font-bold" title="Primary Key">
                                PK
                              </span>
                            )}
                            {fkRef && (
                              <span className="px-1.5 py-0.2 rounded bg-lilac text-lilac-deep font-mono text-[9px] font-bold" title={`References ${fkRef.references_table}.${fkRef.references_column}`}>
                                FK
                              </span>
                            )}
                          </div>
                          <span className="text-[10px] text-moss-soft font-mono">
                            {col.nullable ? 'nullable' : 'not null'}
                          </span>
                        </td>

                        {/* Data Type */}
                        <td className="px-4 py-3 align-top font-mono text-moss-soft text-[11px]">
                          {col.type}
                        </td>

                        {/* Description with Admin Inline Editing */}
                        <td className="px-4 py-3 align-top">
                          {isEditingThisCol ? (
                            <div className="flex flex-col gap-1.5">
                              <input
                                type="text"
                                value={colDescValue}
                                onChange={(e) => setColDescValue(e.target.value)}
                                onKeyDown={(e) => {
                                  if (e.key === 'Enter') handleSaveColDesc(col.name);
                                  if (e.key === 'Escape') setEditingColName(null);
                                }}
                                autoFocus
                                placeholder="Enter column business meaning..."
                                className="w-full px-2.5 py-1 text-xs font-sans text-moss-ink bg-oat border border-line rounded focus:outline-none focus:border-moss-soft"
                              />
                              <div className="flex items-center gap-2 justify-end">
                                <button
                                  type="button"
                                  onClick={() => setEditingColName(null)}
                                  className="text-[11px] text-moss-soft hover:text-moss-ink"
                                >
                                  Cancel
                                </button>
                                <button
                                  type="button"
                                  onClick={() => handleSaveColDesc(col.name)}
                                  disabled={savingGlossary}
                                  className="text-[11px] font-medium text-mint-deep hover:underline"
                                >
                                  Save (Enter)
                                </button>
                              </div>
                            </div>
                          ) : (
                            <div className="flex items-start justify-between gap-2 group">
                              <span className="text-moss-ink leading-relaxed">
                                {colDescription || (
                                  <span className="text-danger/70 italic text-[11px]">
                                    Missing description
                                  </span>
                                )}
                              </span>

                              {isAdmin && (
                                <button
                                  type="button"
                                  onClick={() => startEditColDesc(col.name, colDescription)}
                                  className="opacity-0 group-hover:opacity-100 p-1 text-moss-soft hover:text-moss-ink transition-opacity"
                                  title="Edit description"
                                >
                                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" />
                                  </svg>
                                </button>
                              )}
                            </div>
                          )}
                        </td>

                        {/* Sample Values */}
                        <td className="px-4 py-3 align-top">
                          {sampleVals.length > 0 ? (
                            <div className="flex flex-wrap gap-1">
                              {sampleVals.map((val, vIdx) => (
                                <span
                                  key={`sample-${vIdx}`}
                                  className="px-1.5 py-0.5 rounded bg-oat font-mono text-[10px] text-moss-ink border border-line/60"
                                >
                                  {String(val)}
                                </span>
                              ))}
                            </div>
                          ) : (
                            <span className="text-[10px] text-moss-soft/60 italic">none</span>
                          )}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};

export default SchemaExplorer;
