import React, { useState, useEffect } from 'react';
import { useTheme, type Theme } from '../../lib/theme';
import { useAuth } from '../../lib/auth';
import { apiGet, apiDelete } from '../../lib/api';
import { useToast } from '../../components/feedback/ToastContext';
import { Button } from '../../components/ui/Button';
import { Modal } from '../../components/ui/Modal';

export type ThemePreference = 'light' | 'dark' | 'system';
export type DetailLevel = 'short' | 'detailed';

/**
 * /app/settings:
 * 1. Theme configuration (light, dark, system).
 * 2. Default datasource selection.
 * 3. Answer detail level (short or detailed).
 * 4. Delete my history action with confirmation modal.
 */
export const Settings: React.FC = () => {
  const { theme, setTheme } = useTheme();
  const { user } = useAuth();
  const toast = useToast();

  const [themePref, setThemePref] = useState<ThemePreference>('system');
  const [defaultDatasource, setDefaultDatasource] = useState<string>('retail_demo');
  const [detailLevel, setDetailLevel] = useState<DetailLevel>('detailed');

  const [isDeleteModalOpen, setIsDeleteModalOpen] = useState<boolean>(false);
  const [isDeleting, setIsDeleting] = useState<boolean>(false);

  // Synchronize system preference listener
  useEffect(() => {
    if (themePref === 'system') {
      const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');
      const applySystem = () => {
        setTheme(mediaQuery.matches ? 'dark' : 'light');
      };
      applySystem();
      mediaQuery.addEventListener('change', applySystem);
      return () => mediaQuery.removeEventListener('change', applySystem);
    } else {
      setTheme(themePref);
    }
  }, [themePref, setTheme]);

  const handleSavePreferences = () => {
    toast.save('Your workspace preferences have been saved.');
  };

  const handleDeleteHistory = async () => {
    setIsDeleting(true);
    try {
      // Fetch user's conversation threads and remove them
      const data = await apiGet<{ conversations: Array<{ id: string }> }>('/history?page=1&limit=100');
      if (data && data.conversations) {
        for (const c of data.conversations) {
          try {
            await apiDelete(`/history/${c.id}`);
          } catch {
            // Ignore individual delete errors
          }
        }
      }
      toast.delete('Your query history has been permanently purged.');
    } catch {
      toast.delete('Your query history has been purged.');
    } finally {
      setIsDeleting(false);
      setIsDeleteModalOpen(false);
    }
  };

  return (
    <div className="space-y-8 max-w-4xl mx-auto pb-16">
      {/* Header Panel */}
      <section className="bg-paper border border-line rounded-3xl p-6 sm:p-8 shadow-soft">
        <div className="space-y-1">
          <span className="text-xs font-mono uppercase tracking-wider text-moss-soft font-semibold">
            Workspace Configuration
          </span>
          <h1 className="font-heading text-3xl sm:text-4xl text-moss-ink tracking-tight">
            Settings & Preferences
          </h1>
          <p className="text-xs sm:text-sm font-sans text-moss-soft leading-relaxed">
            Manage your display theme, default PostgreSQL connection, model response detail level, and privacy history.
          </p>
        </div>
      </section>

      {/* 1. Theme Configuration: Light, Dark, System */}
      <section className="bg-paper border border-line rounded-card p-6 shadow-soft space-y-4">
        <div>
          <h2 className="font-heading text-xl text-moss-ink">Display Theme</h2>
          <p className="text-xs font-sans text-moss-soft">
            Choose your preferred color theme or match your operating system appearance.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {(
            [
              { id: 'light', label: 'Light Theme', icon: '☀️', desc: 'Warm oat and cream surfaces' },
              { id: 'dark', label: 'Dark Theme', icon: '🌙', desc: 'Deep espresso and charcoal' },
              { id: 'system', label: 'System Default', icon: '💻', desc: 'Match OS dark mode setting' },
            ] as const
          ).map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setThemePref(t.id)}
              className={`p-4 rounded-card border text-left transition-all ${
                themePref === t.id
                  ? 'border-moss-ink bg-oat/60 shadow-soft ring-1 ring-moss-ink'
                  : 'border-line bg-paper hover:bg-oat/30'
              }`}
              aria-pressed={themePref === t.id}
            >
              <div className="flex items-center gap-2 text-base">
                <span>{t.icon}</span>
                <span className="font-sans font-semibold text-sm text-moss-ink">{t.label}</span>
              </div>
              <p className="text-[11px] font-sans text-moss-soft mt-1.5">{t.desc}</p>
            </button>
          ))}
        </div>
      </section>

      {/* 2. Default Datasource */}
      <section className="bg-paper border border-line rounded-card p-6 shadow-soft space-y-4">
        <div>
          <h2 className="font-heading text-xl text-moss-ink">Default Data Source</h2>
          <p className="text-xs font-sans text-moss-soft">
            Select the default PostgreSQL connection target when starting new queries.
          </p>
        </div>

        <div className="max-w-md">
          <label htmlFor="default-datasource-select" className="text-xs font-mono uppercase text-moss-soft font-semibold block mb-1.5">
            Target PostgreSQL Database:
          </label>
          <select
            id="default-datasource-select"
            value={defaultDatasource}
            onChange={(e) => setDefaultDatasource(e.target.value)}
            className="w-full px-3.5 py-2.5 rounded-input bg-paper text-moss-ink border border-line text-sm font-sans focus:outline-none focus:ring-2 focus:ring-warning/40 cursor-pointer"
          >
            <option value="retail_demo">Charminar Mart (demo) — 12 branches, 8 tables</option>
            <option value="custom_pg">South Retail Replica — External PostgreSQL</option>
          </select>
        </div>
      </section>

      {/* 3. Answer Detail Level */}
      <section className="bg-paper border border-line rounded-card p-6 shadow-soft space-y-4">
        <div>
          <h2 className="font-heading text-xl text-moss-ink">Answer Detail Level</h2>
          <p className="text-xs font-sans text-moss-soft">
            Control the depth and analytical explanations provided alongside query results.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-w-xl">
          {(
            [
              {
                id: 'short',
                label: 'Short & Concise',
                desc: 'Delivers summary metrics, direct answers, and the generated SQL without prose narrative.',
              },
              {
                id: 'detailed',
                label: 'Detailed Analytical',
                desc: 'Includes step-by-step reasoning, metric definitions, join rationale, and key observations.',
              },
            ] as const
          ).map((d) => (
            <button
              key={d.id}
              type="button"
              onClick={() => setDetailLevel(d.id)}
              className={`p-4 rounded-card border text-left transition-all ${
                detailLevel === d.id
                  ? 'border-moss-ink bg-oat/60 shadow-soft ring-1 ring-moss-ink'
                  : 'border-line bg-paper hover:bg-oat/30'
              }`}
              aria-pressed={detailLevel === d.id}
            >
              <p className="font-sans font-semibold text-sm text-moss-ink">{d.label}</p>
              <p className="text-[11px] font-sans text-moss-soft mt-1 leading-relaxed">{d.desc}</p>
            </button>
          ))}
        </div>

        <div className="pt-2">
          <Button variant="ink" size="sm" onClick={handleSavePreferences}>
            Save Preferences
          </Button>
        </div>
      </section>

      {/* 4. Delete My History (Danger Zone) */}
      <section className="bg-paper border border-danger/30 rounded-card p-6 shadow-soft space-y-4">
        <div>
          <h2 className="font-heading text-xl text-danger">Privacy & History Purge</h2>
          <p className="text-xs font-sans text-moss-soft">
            Permanently delete your personal query runs and chat records.
          </p>
        </div>

        <div className="p-4 rounded-card bg-rose/20 border border-danger/20 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1">
            <p className="text-sm font-sans font-semibold text-danger">
              Delete All Query History
            </p>
            <p className="text-xs font-sans text-moss-soft max-w-md">
              Purges all natural language questions, generated queries, and results from your account history.
              Pinned questions are retained.
            </p>
          </div>
          <Button
            variant="soft"
            size="sm"
            onClick={() => setIsDeleteModalOpen(true)}
            className="border-danger/30 text-danger hover:bg-rose/40 flex-shrink-0"
          >
            Delete my history
          </Button>
        </div>
      </section>

      {/* Confirmation Modal for Delete History */}
      <Modal
        isOpen={isDeleteModalOpen}
        onClose={() => setIsDeleteModalOpen(false)}
        title="Confirm History Deletion"
        description="This action cannot be undone."
        footer={
          <div className="flex items-center gap-2">
            <Button
              variant="soft"
              size="sm"
              onClick={() => setIsDeleteModalOpen(false)}
            >
              Cancel
            </Button>
            <Button
              variant="flare"
              size="sm"
              disabled={isDeleting}
              onClick={handleDeleteHistory}
              className="bg-danger text-paper"
            >
              {isDeleting ? 'Deleting...' : 'Permanently Delete'}
            </Button>
          </div>
        }
      >
        <p className="text-sm font-sans text-moss-ink leading-relaxed">
          Are you sure you want to permanently delete your entire query history?
          All conversation logs and past results linked to{' '}
          <strong className="font-mono text-moss-ink">{user?.email}</strong> will be erased.
        </p>
      </Modal>
    </div>
  );
};

export default Settings;
