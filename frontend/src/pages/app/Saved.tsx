import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { apiGet, apiDelete, apiPatch } from '../../lib/api';
import { Modal } from '../../components/ui/Modal';

export interface SavedQuestionItem {
  id: number;
  user_id: number;
  question: string;
  label: string | null;
  created_at: string;
}

/** Format timestamp into friendly relative or localized time */
function formatSavedTime(dateStr: string): string {
  try {
    const d = new Date(dateStr);
    const now = new Date();
    const diffMs = now.getTime() - d.getTime();
    const diffHours = diffMs / (1000 * 60 * 60);

    if (diffHours < 24 && d.getDate() === now.getDate()) {
      return `Today at ${d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`;
    }
    if (diffHours < 48) {
      return `Yesterday at ${d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`;
    }
    return d.toLocaleDateString([], {
      month: 'short',
      day: 'numeric',
      year: d.getFullYear() !== now.getFullYear() ? 'numeric' : undefined,
    });
  } catch {
    return dateStr;
  }
}

/**
 * /app/saved page:
 * - Peach header panel
 * - Grid of saved questions with label, last run time, and flare-free 'Run now' ink button
 * - Inline rename support
 * - Delete action with confirm Modal
 * - Empty state with serif message and button to chat
 * - TanStack Query integration
 */
export const Saved: React.FC = () => {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  // Inline rename state
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editLabel, setEditLabel] = useState<string>('');

  // Delete modal state
  const [deleteTarget, setDeleteTarget] = useState<SavedQuestionItem | null>(null);

  // TanStack Query to fetch saved questions
  const { data: savedQuestions = [], isLoading } = useQuery<SavedQuestionItem[]>({
    queryKey: ['saved'],
    queryFn: async () => {
      return apiGet<SavedQuestionItem[]>('/saved');
    },
  });

  // Delete Mutation
  const deleteMutation = useMutation({
    mutationFn: async (id: number) => {
      return apiDelete(`/saved/${id}`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['saved'] });
      setDeleteTarget(null);
    },
  });

  // Rename Mutation
  const renameMutation = useMutation({
    mutationFn: async ({ id, label }: { id: number; label: string }) => {
      return apiPatch(`/saved/${id}`, { label });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['saved'] });
      setEditingId(null);
    },
  });

  const handleStartRename = (item: SavedQuestionItem) => {
    setEditingId(item.id);
    setEditLabel(item.label || item.question);
  };

  const handleSaveRename = (id: number) => {
    if (!editLabel.trim()) return;
    renameMutation.mutate({ id, label: editLabel.trim() });
  };

  const handleRunNow = (questionText: string) => {
    // Navigate to chat and run query immediately
    navigate(`/app?q=${encodeURIComponent(questionText)}`);
  };

  return (
    <div className="max-w-content mx-auto px-4 py-8 space-y-8">
      {/* 1. Peach Header Panel */}
      <div className="bg-peach/30 dark:bg-peach/15 border border-line rounded-3xl p-6 sm:p-8 shadow-soft flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
        <div className="space-y-2 max-w-xl">
          <span className="text-xs font-mono font-semibold uppercase tracking-wider text-moss-soft">
            Pinned Queries
          </span>
          <h1 className="font-serif text-3xl sm:text-4xl text-moss-ink tracking-tight">
            Saved Questions
          </h1>
          <p className="font-sans text-sm text-moss-soft leading-relaxed">
            Curated list of frequent analytical queries. Re-run recurring reports with one click against the active Charminar Mart demo database.
          </p>
        </div>

        <button
          type="button"
          onClick={() => navigate('/app')}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-moss-ink text-oat font-sans text-xs sm:text-sm font-medium hover:bg-moss-ink/90 transition-all shadow-xs cursor-pointer hover:scale-[1.02] shrink-0"
        >
          <span>Ask new question</span>
          <span>→</span>
        </button>
      </div>

      {/* 2. Grid of Saved Questions */}
      {isLoading ? (
        <div className="py-20 text-center text-sm font-sans text-moss-soft space-y-3">
          <div className="w-6 h-6 mx-auto rounded-full border-2 border-moss-ink border-t-transparent animate-spin" />
          <p>Loading saved questions...</p>
        </div>
      ) : savedQuestions.length === 0 ? (
        /* Empty State with Serif Message */
        <div className="bg-paper border border-line rounded-3xl p-12 text-center shadow-soft max-w-md mx-auto my-8 space-y-4">
          <div className="w-12 h-12 rounded-2xl bg-peach/40 border border-line mx-auto flex items-center justify-center text-moss-ink">
            <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M5 5a2 2 0 012-2h10a2 2 0 012 2v16l-7-3.5L5 21V5z" />
            </svg>
          </div>
          <h2 className="font-serif text-2xl sm:text-3xl text-moss-ink">
            No saved questions yet
          </h2>
          <p className="font-sans text-xs sm:text-sm text-moss-soft leading-relaxed">
            Pin frequent questions from your chat result cards or query history to build your curated analytical dashboard.
          </p>
          <div className="pt-2">
            <button
              type="button"
              onClick={() => navigate('/app')}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-moss-ink text-oat font-sans text-xs sm:text-sm font-medium hover:bg-moss-ink/90 transition-all shadow-xs cursor-pointer hover:scale-[1.02]"
            >
              <span>Explore Chat</span>
              <span>→</span>
            </button>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {savedQuestions.map((item) => {
            const isEditing = editingId === item.id;

            return (
              <div
                key={item.id}
                className="bg-paper border border-line rounded-2xl p-5 shadow-soft hover:shadow-warm-soft transition-all duration-fast flex flex-col justify-between gap-5 group"
              >
                {/* Top Section: Label & Inline Rename */}
                <div className="space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    {isEditing ? (
                      <div className="flex items-center gap-1.5 w-full">
                        <input
                          type="text"
                          value={editLabel}
                          onChange={(e) => setEditLabel(e.target.value)}
                          aria-label="Rename saved question"
                          onKeyDown={(e) => {
                            if (e.key === 'Enter') handleSaveRename(item.id);
                            if (e.key === 'Escape') setEditingId(null);
                          }}
                          autoFocus
                          className="flex-1 px-2.5 py-1 text-xs font-sans font-medium text-moss-ink bg-oat border border-line rounded-lg focus:outline-none focus:border-lilac-deep"
                        />
                        <button
                          type="button"
                          onClick={() => handleSaveRename(item.id)}
                          className="p-1 text-xs font-medium text-mint-deep hover:bg-mint/40 rounded transition-colors"
                          title="Save label"
                        >
                          ✓
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditingId(null)}
                          className="p-1 text-xs font-medium text-moss-soft hover:bg-oat rounded transition-colors"
                          title="Cancel"
                        >
                          ✕
                        </button>
                      </div>
                    ) : (
                      <div className="flex items-center gap-2 flex-1 min-w-0">
                        <h3 className="font-sans text-sm font-semibold text-moss-ink truncate">
                          {item.label || item.question}
                        </h3>
                        <button
                          type="button"
                          onClick={() => handleStartRename(item)}
                          className="opacity-0 group-hover:opacity-100 p-1 text-moss-soft hover:text-moss-ink transition-opacity cursor-pointer"
                          title="Rename label"
                        >
                          <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" />
                          </svg>
                        </button>
                      </div>
                    )}

                    {/* Delete button */}
                    <button
                      type="button"
                      onClick={() => setDeleteTarget(item)}
                      className="opacity-0 group-hover:opacity-100 p-1 text-moss-soft hover:text-danger hover:bg-rose/40 rounded transition-all cursor-pointer shrink-0"
                      title="Delete saved question"
                    >
                      <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                      </svg>
                    </button>
                  </div>

                  {/* Question description string */}
                  <p className="text-xs font-sans text-moss-soft line-clamp-3 leading-relaxed">
                    {item.question}
                  </p>
                </div>

                {/* Bottom Row: Last run time and Flare-Free 'Run now' Ink Button */}
                <div className="flex items-center justify-between pt-3 border-t border-line/60 text-xs font-sans">
                  <span className="text-[11px] text-moss-soft">
                    Saved {formatSavedTime(item.created_at)}
                  </span>

                  {/* FLARE-FREE INK RUN NOW BUTTON */}
                  <button
                    type="button"
                    onClick={() => handleRunNow(item.question)}
                    className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-moss-ink text-oat hover:bg-moss-ink/90 font-sans text-xs font-medium transition-all shadow-xs cursor-pointer hover:scale-[1.02]"
                    title="Run query now in chat"
                  >
                    <span>Run now</span>
                    <svg className="w-3 h-3 ml-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14 5l7 7m0 0l-7 7m7-7H3" />
                    </svg>
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Confirmation Modal for Deletion */}
      <Modal
        isOpen={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        title="Remove Saved Question?"
        description="Are you sure you want to delete this pinned query? You can always pin it again from chat results."
        footer={
          <div className="flex items-center justify-end gap-3 pt-3">
            <button
              type="button"
              onClick={() => setDeleteTarget(null)}
              className="px-4 py-2 rounded-full border border-line bg-paper text-moss-ink hover:bg-oat text-xs font-sans font-medium transition-colors"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={() => {
                if (deleteTarget) deleteMutation.mutate(deleteTarget.id);
              }}
              disabled={deleteMutation.isPending}
              className="px-4 py-2 rounded-full bg-danger text-white hover:bg-danger/90 text-xs font-sans font-medium transition-colors shadow-xs"
            >
              {deleteMutation.isPending ? 'Removing...' : 'Remove'}
            </button>
          </div>
        }
      >
        {deleteTarget && (
          <div className="p-3 bg-oat/50 rounded-xl border border-line text-xs font-sans text-moss-ink my-2">
            <span className="font-semibold block mb-0.5">Question:</span>
            <p className="truncate italic font-medium">"{deleteTarget.label || deleteTarget.question}"</p>
          </div>
        )}
      </Modal>
    </div>
  );
};

export default Saved;
