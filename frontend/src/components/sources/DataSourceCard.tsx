import React, { useState } from 'react';
import type { DataSourceItem, TestConnectionResult } from './types';
import { Badge } from '../ui/Badge';
import { apiPost } from '../../lib/api';

export interface DataSourceCardProps {
  datasource: DataSourceItem;
  isSelected?: boolean;
  onSelect: (datasource: DataSourceItem) => void;
  className?: string;
}

/**
 * DataSourceCard:
 * - Displays name (demo labelled 'Charminar Mart (demo)')
 * - Type: PostgreSQL (Demo DB or External Replica)
 * - Status badge: 'Ready' (mint) or 'Needs descriptions' (rose)
 * - Table count
 * - Test connection action
 */
export const DataSourceCard: React.FC<DataSourceCardProps> = ({
  datasource,
  isSelected = false,
  onSelect,
  className = '',
}) => {
  const [testing, setTesting] = useState<boolean>(false);
  const [testResult, setTestResult] = useState<{ success: boolean; message: string } | null>(null);

  const displayName = datasource.is_demo
    ? 'Charminar Mart (demo)'
    : datasource.name;

  const handleTestConnection = async (e: React.MouseEvent) => {
    e.stopPropagation();
    if (testing) return;
    setTesting(true);
    setTestResult(null);

    try {
      const res = await apiPost<TestConnectionResult>(`/datasources/${datasource.id}/test`);
      setTestResult({
        success: true,
        message: `Connected (${res.latency_ms}ms) • ${res.tables_count} tables`,
      });
      setTimeout(() => setTestResult(null), 4000);
    } catch (err: any) {
      setTestResult({
        success: false,
        message: err.message || 'Connection test failed',
      });
      setTimeout(() => setTestResult(null), 4000);
    } finally {
      setTesting(false);
    }
  };

  return (
    <div
      onClick={() => onSelect(datasource)}
      className={`bg-paper border rounded-2xl p-5 shadow-soft hover:shadow-warm-soft transition-all duration-fast cursor-pointer flex flex-col justify-between gap-4 group ${
        isSelected
          ? 'border-moss-ink ring-2 ring-moss-ink/15 shadow-warm-soft'
          : 'border-line hover:border-moss-soft/50'
      } ${className}`}
    >
      {/* Top Header: Name & Status Badge */}
      <div className="space-y-1.5">
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-2">
            <span
              className={`w-2.5 h-2.5 rounded-full ${
                datasource.can_query ? 'bg-mint-deep' : 'bg-danger'
              }`}
            />
            <h3 className="font-heading text-lg font-normal text-moss-ink">
              {displayName}
            </h3>
          </div>

          {/* Status Badge */}
          {datasource.can_query ? (
            <Badge variant="success" dot>
              Ready
            </Badge>
          ) : (
            <Badge variant="danger" dot>
              Needs descriptions
            </Badge>
          )}
        </div>

        <p className="text-xs font-sans text-moss-soft">
          {datasource.is_demo ? 'Internal Retail PostgreSQL Demo' : `PostgreSQL • ${datasource.host}:${datasource.port}/${datasource.database_name}`}
        </p>
      </div>

      {/* Query Readiness Notice if missing descriptions */}
      {!datasource.can_query && (
        <div className="p-2.5 bg-rose/25 rounded-xl border border-danger/25 text-[11px] font-sans text-danger leading-relaxed">
          <span className="font-semibold block">Cannot be queried:</span>
          Draft glossary descriptions must be completed by an administrator before natural language queries can run.
        </div>
      )}

      {/* Test Connection Output Feedback */}
      {testResult && (
        <div
          className={`p-2 rounded-xl text-xs font-sans border ${
            testResult.success
              ? 'bg-mint/40 text-mint-deep border-mint-deep/30'
              : 'bg-rose/40 text-danger border-danger/30'
          }`}
        >
          {testResult.message}
        </div>
      )}

      {/* Bottom Footer: Tables Count & Actions */}
      <div className="flex items-center justify-between pt-3 border-t border-line/60 text-xs font-sans">
        <span className="font-mono text-moss-soft text-[11px]">
          {datasource.tables_count !== undefined ? `${datasource.tables_count} tables` : 'PostgreSQL DB'}
        </span>

        <div className="flex items-center gap-2">
          {/* Test connection button */}
          <button
            type="button"
            onClick={handleTestConnection}
            disabled={testing}
            className="px-2.5 py-1 rounded-full border border-line bg-oat/50 hover:bg-oat text-moss-ink text-[11px] font-sans transition-colors cursor-pointer"
            title="Test connection reachability and read-only status"
          >
            {testing ? 'Testing...' : 'Test connection'}
          </button>

          <span className="text-xs text-moss-soft font-medium group-hover:text-moss-ink transition-colors">
            Explore schema →
          </span>
        </div>
      </div>
    </div>
  );
};

export default DataSourceCard;
