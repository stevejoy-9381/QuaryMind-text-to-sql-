import React, { useState } from 'react';
import type { UserRole } from '../../lib/auth';
import type { RolePreviewSample } from './types';
import { SAMPLE_ROLE_PREVIEWS } from './constants';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';

export interface RolePreviewProps {
  initialRole?: UserRole;
  onClose?: () => void;
}

/**
 * Interactive 'Preview as role' sandbox allowing administrators to run sample queries
 * and observe the concrete differential enforcement applied by the server across roles.
 */
export function RolePreview({ initialRole = 'viewer', onClose }: RolePreviewProps): React.ReactElement {
  const [activeRole, setActiveRole] = useState<UserRole>(initialRole);
  const [selectedSampleId, setSelectedSampleId] = useState<string>(SAMPLE_ROLE_PREVIEWS[1].id);
  const [isExecuting, setIsExecuting] = useState<boolean>(false);
  const [hasExecuted, setHasExecuted] = useState<boolean>(true);

  const currentSample =
    SAMPLE_ROLE_PREVIEWS.find((s) => s.id === selectedSampleId) || SAMPLE_ROLE_PREVIEWS[0];
  const outcome = currentSample.roleOutcomes[activeRole];

  const handleRunQuery = () => {
    setIsExecuting(true);
    setHasExecuted(false);
    // WHY: Simulate server roundtrip validation latency (250ms) to illustrate active evaluation
    setTimeout(() => {
      setIsExecuting(false);
      setHasExecuted(true);
    }, 250);
  };

  return (
    <div className="bg-paper border border-line rounded-card p-6 shadow-soft space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-line">
        <div>
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-lilac animate-pulse" />
            <h2 className="font-heading text-xl text-moss-ink">Role Access Preview Simulator</h2>
          </div>
          <p className="text-xs font-sans text-moss-soft mt-0.5">
            Evaluate how query planning and server-side RBAC guards behave under different roles.
          </p>
        </div>

        {/* Role Selector Tabs */}
        <div className="flex items-center gap-1.5 p-1 rounded-full bg-oat border border-line">
          {(['admin', 'analyst', 'viewer'] as UserRole[]).map((r) => (
            <button
              key={r}
              type="button"
              onClick={() => {
                setActiveRole(r);
                setHasExecuted(true);
              }}
              className={`px-3 py-1 rounded-full text-xs font-sans font-semibold capitalize transition-all ${
                activeRole === r
                  ? r === 'admin'
                    ? 'bg-rose text-danger shadow-soft'
                    : r === 'analyst'
                    ? 'bg-lilac text-lilac-deep shadow-soft'
                    : 'bg-moss-ink text-oat shadow-soft'
                  : 'text-moss-soft hover:text-moss-ink'
              }`}
            >
              {r}
            </button>
          ))}
        </div>
      </div>

      {/* Sample Question Selection */}
      <div className="space-y-2">
        <label htmlFor="sample-question-select" className="text-xs font-mono uppercase text-moss-soft font-semibold">
          Select Sample Benchmark Question:
        </label>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
          {SAMPLE_ROLE_PREVIEWS.map((sample: RolePreviewSample) => (
            <button
              key={sample.id}
              type="button"
              onClick={() => {
                setSelectedSampleId(sample.id);
                setHasExecuted(true);
              }}
              className={`text-left p-3 rounded-card border text-xs font-sans transition-all ${
                selectedSampleId === sample.id
                  ? 'border-lilac-deep/60 bg-lilac/20 shadow-soft'
                  : 'border-line bg-paper hover:bg-oat/50'
              }`}
            >
              <p className="font-semibold text-moss-ink">{sample.title}</p>
              <p className="text-moss-soft text-[11px] mt-1 line-clamp-2">{sample.question}</p>
            </button>
          ))}
        </div>
      </div>

      {/* Active Question Box & Run Button */}
      <div className="p-4 rounded-card bg-oat/40 border border-line flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-1">
          <span className="text-[10px] font-mono uppercase tracking-wider text-moss-soft font-semibold">
            Prompt Under Test:
          </span>
          <p className="text-sm font-sans font-medium text-moss-ink italic">
            "{currentSample.question}"
          </p>
        </div>
        <Button
          variant="ink"
          size="sm"
          disabled={isExecuting}
          onClick={handleRunQuery}
          className="flex-shrink-0"
        >
          {isExecuting ? 'Simulating Server RBAC...' : `Run as ${activeRole}`}
        </Button>
      </div>

      {/* Execution Results Display */}
      {hasExecuted && (
        <div className="space-y-3 pt-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono uppercase text-moss-soft font-semibold">
              Server RBAC Evaluation Outcome:
            </span>
            <div className="flex items-center gap-2">
              <span className="text-xs font-sans text-moss-soft">Simulated Role:</span>
              <Badge
                variant={
                  activeRole === 'admin'
                    ? 'danger'
                    : activeRole === 'analyst'
                    ? 'info'
                    : 'neutral'
                }
              >
                {activeRole}
              </Badge>
              <Badge variant={outcome.allowed ? 'success' : 'danger'} dot>
                {outcome.statusText}
              </Badge>
            </div>
          </div>

          {/* Outcome Details Card */}
          {outcome.allowed ? (
            <div className="space-y-2 p-4 rounded-card bg-mint/20 border border-mint-deep/30">
              <div className="flex items-center gap-2 text-mint-deep font-semibold text-xs font-mono uppercase">
                <span>✓</span> Query Permitted & Executed
              </div>
              <p className="text-xs font-sans text-moss-soft">{outcome.serverRule}</p>
              {outcome.sqlPreview && (
                <div className="mt-2">
                  <p className="text-[11px] font-mono uppercase text-moss-soft mb-1">
                    Generated PostgreSQL Query:
                  </p>
                  <pre className="p-3 rounded-input bg-paper border border-line text-xs font-mono text-moss-ink overflow-x-auto leading-relaxed">
                    {outcome.sqlPreview}
                  </pre>
                </div>
              )}
            </div>
          ) : (
            <div className="space-y-2 p-4 rounded-card bg-rose/25 border border-danger/30">
              <div className="flex items-center gap-2 text-danger font-semibold text-xs font-mono uppercase">
                <span>🛑</span> Access Refused by Server Security Middleware
              </div>
              <div className="p-3 rounded-input bg-paper border border-danger/20 font-sans text-xs text-danger leading-relaxed">
                <span className="font-semibold">Server Response (HTTP 403): </span>
                {outcome.refusalMessage}
              </div>
              <p className="text-xs font-sans text-moss-soft">
                <span className="font-mono font-semibold text-moss-ink">Server Rule: </span>
                {outcome.serverRule}
              </p>
            </div>
          )}
        </div>
      )}

      {onClose && (
        <div className="flex justify-end pt-2 border-t border-line">
          <Button variant="soft" size="sm" onClick={onClose}>
            Close Simulator
          </Button>
        </div>
      )}
    </div>
  );
}

export default RolePreview;
