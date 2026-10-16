import React, { useState } from 'react';
import { Modal } from '../ui/Modal';
import { apiPost } from '../../lib/api';
import type { DataSourceDetail, TestConnectionResult } from './types';

export interface AddDataSourceModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (newDs: DataSourceDetail) => void;
}

/**
 * AddDataSourceModal (Admin only):
 * - Datasource Name
 * - Read-only Connection string (Never displayed after saving)
 * - Warning about read-only credentials
 * - 'Test connection' button showing clear success or error with backend hint
 */
export const AddDataSourceModal: React.FC<AddDataSourceModalProps> = ({
  isOpen,
  onClose,
  onSuccess,
}) => {
  const [name, setName] = useState<string>('');
  const [connectionUrl, setConnectionUrl] = useState<string>('');

  const [testing, setTesting] = useState<boolean>(false);
  const [testResult, setTestResult] = useState<{
    success: boolean;
    message: string;
    hint?: string;
  } | null>(null);

  const [submitting, setSubmitting] = useState<boolean>(false);
  const [submitError, setSubmitError] = useState<{ message: string; hint?: string } | null>(null);

  const resetForm = () => {
    setName('');
    setConnectionUrl('');
    setTestResult(null);
    setSubmitError(null);
  };

  const handleClose = () => {
    resetForm();
    onClose();
  };

  // Test connection string before saving
  const handleTestConnection = async () => {
    if (!connectionUrl.trim()) {
      setTestResult({
        success: false,
        message: 'Please provide a PostgreSQL connection URL to test.',
        hint: 'Example: postgresql://readonly_user:password@hostname:5432/dbname',
      });
      return;
    }

    setTesting(true);
    setTestResult(null);

    try {
      const res = await apiPost<TestConnectionResult>('/datasources/test-connection', {
        connection_url: connectionUrl.trim(),
      });
      setTestResult({
        success: true,
        message: `Connected successfully (${res.latency_ms}ms) • Database: ${res.database} • ${res.tables_count} tables detected. Read-only verified.`,
      });
    } catch (err: any) {
      setTestResult({
        success: false,
        message: err.message || 'Connection test failed',
        hint: err.hint || err.data?.hint || 'Check host, port, credentials, and network firewall rules.',
      });
    } finally {
      setTesting(false);
    }
  };

  // Save new datasource
  const handleSaveDataSource = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !connectionUrl.trim()) return;

    setSubmitting(true);
    setSubmitError(null);

    try {
      const res = await apiPost<DataSourceDetail>('/datasources', {
        name: name.trim(),
        connection_url: connectionUrl.trim(),
      });

      // Clear connection string from memory immediately (DO NOT display after saving)
      resetForm();
      onSuccess(res);
      onClose();
    } catch (err: any) {
      setSubmitError({
        message: err.message || 'Failed to register datasource.',
        hint: err.hint || err.data?.hint,
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={handleClose}
      title="Add PostgreSQL Data Source"
      description="Connect a read-only database. QueryMind will introspect tables, foreign keys, and generate a draft glossary."
      footer={
        <div className="flex items-center justify-between gap-3 pt-3 w-full">
          {/* Test Connection Button */}
          <button
            type="button"
            onClick={handleTestConnection}
            disabled={testing || !connectionUrl.trim()}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full border border-line bg-paper hover:bg-oat text-moss-ink text-xs font-sans font-medium transition-colors cursor-pointer shadow-xs disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {testing ? (
              <>
                <span className="w-2.5 h-2.5 rounded-full border-2 border-moss-ink border-t-transparent animate-spin" />
                <span>Testing connection...</span>
              </>
            ) : (
              <>
                <span>⚡ Test connection</span>
              </>
            )}
          </button>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleClose}
              className="px-4 py-2 rounded-full text-xs font-sans text-moss-soft hover:bg-oat transition-colors"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={handleSaveDataSource}
              disabled={submitting || !name.trim() || !connectionUrl.trim()}
              className="px-5 py-2 rounded-full bg-moss-ink text-oat text-xs font-sans font-medium hover:bg-moss-ink/90 transition-all shadow-xs cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {submitting ? 'Connecting...' : 'Connect datasource'}
            </button>
          </div>
        </div>
      }
    >
      <form onSubmit={handleSaveDataSource} className="space-y-4 my-2">
        {/* Warning text about read-only credentials */}
        <div className="p-3.5 bg-butter/30 dark:bg-butter/15 border border-butter-dark/40 rounded-xl text-xs font-sans text-moss-ink space-y-1">
          <div className="flex items-center gap-1.5 font-semibold text-warning">
            <span>⚠ Read-Only Credentials Enforced:</span>
          </div>
          <p className="leading-relaxed text-moss-ink">
            Credentials must have read-only privileges. Connections with superuser, INSERT, UPDATE, DELETE, or DDL rights will be automatically rejected.
          </p>
        </div>

        {/* Datasource Name */}
        <div className="space-y-1">
          <label className="block text-xs font-sans font-medium text-moss-ink">
            Datasource Name
          </label>
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. South Retail Replica"
            required
            className="w-full px-3.5 py-2 text-xs font-sans bg-paper border border-line rounded-lg focus:outline-none focus:border-moss-soft text-moss-ink"
          />
        </div>

        {/* Connection String Input */}
        <div className="space-y-1">
          <label className="block text-xs font-sans font-medium text-moss-ink">
            Read-only PostgreSQL Connection String
          </label>
          <input
            type="password"
            value={connectionUrl}
            onChange={(e) => setConnectionUrl(e.target.value)}
            placeholder="postgresql://readonly_user:password@hostname:5432/database"
            required
            autoComplete="off"
            className="w-full px-3.5 py-2 text-xs font-mono bg-paper border border-line rounded-lg focus:outline-none focus:border-moss-soft text-moss-ink"
          />
          <p className="text-[11px] text-moss-soft font-sans">
            Encrypted with Fernet key at rest. Never displayed or exposed to clients after saving.
          </p>
        </div>

        {/* Test Connection Result Banner */}
        {testResult && (
          <div
            className={`p-3 rounded-xl text-xs font-sans border transition-all ${
              testResult.success
                ? 'bg-mint/35 text-mint-deep border-mint-deep/30'
                : 'bg-rose/30 text-danger border-danger/30'
            }`}
          >
            <div className="flex items-center gap-1.5 font-semibold">
              <span>{testResult.success ? '✓' : '✕'}</span>
              <span>{testResult.message}</span>
            </div>
            {testResult.hint && (
              <p className="mt-1.5 text-[11px] text-moss-ink bg-paper/60 p-2 rounded-lg border border-line/60">
                <span className="font-semibold text-danger">Hint: </span>
                {testResult.hint}
              </p>
            )}
          </div>
        )}

        {/* Submission Error Banner */}
        {submitError && (
          <div className="p-3 bg-rose/30 text-danger border border-danger/30 rounded-xl text-xs font-sans">
            <p className="font-semibold">{submitError.message}</p>
            {submitError.hint && (
              <p className="mt-1 text-[11px] text-moss-ink">
                <span className="font-semibold text-danger">Hint: </span>
                {submitError.hint}
              </p>
            )}
          </div>
        )}
      </form>
    </Modal>
  );
};

export default AddDataSourceModal;
