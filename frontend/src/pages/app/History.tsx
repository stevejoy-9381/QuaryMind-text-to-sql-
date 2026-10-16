import React, { useState, useEffect, useRef, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { useInfiniteQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { apiGet, apiPost, apiDelete } from '../../lib/api';
import { Badge } from '../../components/ui/Badge';
import { Modal } from '../../components/ui/Modal';

export interface ConversationSummary {
  id: string;
  user_id: number;
  title: string;
  created_at: string;
  message_count: number;
  status: string;
  duration_ms: number;
  tokens: number;
}

export interface PaginatedHistory {
  items: ConversationSummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

type DateFilter = 'all' | 'today' | '7d' | '30d';

/** Format created timestamp into friendly relative or localized time */
function formatHistoryTime(dateStr: string): string {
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

/** Check if conversation date matches selected date filter pill */
function matchesDateFilter(dateStr: string, filter: DateFilter): boolean {
  if (filter === 'all') return true;
  try {
    const d = new Date(dateStr).getTime();
    const now = Date.now();
    const diffMs = now - d;

    if (filter === 'today') {
      return diffMs <= 24 * 60 * 60 * 1000;
    }
    if (filter === '7d') {
      return diffMs <= 7 * 24 * 60 * 60 * 1000;
    }
    if (filter === '30d') {
      return diffMs <= 30 * 24 * 60 * 60 * 1000;
    }
  } catch {
    return true;
  }
  return true;
}

/**
 * /app/history page:
 * - Search box with clear action
 * - Date filter pills (Today, 7 days, 30 days)
 * - List of paper cards (question, time, status badge, duration, tokens)
 * - Click opens the conversation in the chat page
 * - Hover actions: Re-run, Save, Delete (with confirm Modal)
 * - Empty state with serif message and button to chat
 * - Pagination with infinite scroll using TanStack Query
 */
export const History: React.FC = () => {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState<string>('');
  const [debouncedSearch, setDebouncedSearch] = useState<string>('');
  const [dateFilter, setDateFilter] = useState<DateFilter>('all');

  // Deletion modal state
  const [deleteTarget, setDeleteTarget] = useState<ConversationSummary | null>(null);
  const [savedFeedback, setSavedFeedback] = useState<string | null>(null);

  const loadMoreRef = useRef<HTMLDivElement>(null);

  // Debounce search input by 300ms
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(search);
    }, 300);
    return () => clearTimeout(timer);
  }, [search]);

  // TanStack Infinite Query for paginated history
  const {
    data,
    fetchNextPage,
    hasNextPage,
    isFetchingNextPage,
    isLoading,
    isError,
  } = useInfiniteQuery<PaginatedHistory>({
    queryKey: ['history', debouncedSearch],
    initialPageParam: 1,
    queryFn: async ({ pageParam = 1 }) => {
      const q = debouncedSearch.trim() ? `&search=${encodeURIComponent(debouncedSearch.trim())}` : '';
      return apiGet<PaginatedHistory>(`/history?page=${pageParam}&page_size=15${q}`);
    },
    getNextPageParam: (lastPage) => {
      if (lastPage.page < lastPage.total_pages) {
        return lastPage.page + 1;
      }
      return undefined;
    },
  });

  // IntersectionObserver for Infinite Scroll
  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0].isIntersecting && hasNextPage && !isFetchingNextPage) {
          fetchNextPage();
        }
      },
      { threshold: 0.2 }
    );

    const el = loadMoreRef.current;
    if (el) observer.observe(el);

    return () => {
      if (el) observer.unobserve(el);
    };
  }, [hasNextPage, isFetchingNextPage, fetchNextPage]);

  // Flatten pages into items
  const allConversations = useMemo(() => {
    if (!data?.pages) return [];
    return data.pages.flatMap((p) => p.items);
  }, [data]);

  // Filter conversations by date filter pill
  const filteredConversations = useMemo(() => {
    return allConversations.filter((c) => matchesDateFilter(c.created_at, dateFilter));
  }, [allConversations, dateFilter]);

  // Delete Conversation Mutation
  const deleteMutation = useMutation({
    mutationFn: async (id: string) => {
      return apiDelete(`/history/${id}`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['history'] });
      setDeleteTarget(null);
    },
  });

  // Save Question Mutation
  const handleSaveQuestion = async (e: React.MouseEvent, c: ConversationSummary) => {
    e.stopPropagation();
    try {
      await apiPost('/saved', {
        question: c.title,
        label: c.title.slice(0, 50),
      });
      setSavedFeedback(`Saved "${c.title.slice(0, 25)}..."`);
      setTimeout(() => setSavedFeedback(null), 3000);
      queryClient.invalidateQueries({ queryKey: ['saved'] });
    } catch {
      setSavedFeedback('Question already saved');
      setTimeout(() => setSavedFeedback(null), 3000);
    }
  };

  // Click card opens conversation in Chat
  const handleOpenConversation = (conversationId: string) => {
    navigate(`/app?conversation_id=${conversationId}`);
  };

  // Re-run handler: navigates to chat and sends question
  const handleRerun = (e: React.MouseEvent, question: string) => {
    e.stopPropagation();
    navigate(`/app?q=${encodeURIComponent(question)}`);
  };

  return (
    <div className="max-w-[860px] mx-auto px-4 py-8 space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-2">
        <div>
          <h1 className="font-serif text-3xl sm:text-4xl text-moss-ink tracking-tight">
            Query History
          </h1>
          <p className="font-sans text-sm text-moss-soft mt-1">
            Review past execution traces, verify generated SQL, and re-run questions.
          </p>
        </div>

        {savedFeedback && (
          <span className="text-xs font-sans text-mint-deep bg-mint/50 border border-mint-deep/30 px-3 py-1 rounded-full animate-fade-in">
            ✓ {savedFeedback}
          </span>
        )}
      </div>

      {/* Search and Date Filter Bar */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-4 bg-paper border border-line rounded-2xl p-3 shadow-soft">
        {/* Search Input Box */}
        <div className="relative flex-1">
          <svg
            className="w-4 h-4 text-moss-soft absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
          </svg>
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search past questions, SQL keywords, or results..."
            aria-label="Search past queries"
            className="w-full pl-10 pr-8 py-2 bg-transparent text-sm font-sans text-moss-ink placeholder:text-moss-soft/70 focus:outline-none"
          />
          {search && (
            <button
              type="button"
              onClick={() => setSearch('')}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-moss-soft hover:text-moss-ink text-xs"
              aria-label="Clear search"
            >
              ✕
            </button>
          )}
        </div>

        {/* Date Filter Pills */}
        <div className="flex items-center gap-1.5 shrink-0 border-t sm:border-t-0 sm:border-l border-line/70 pt-2 sm:pt-0 sm:pl-4">
          {(
            [
              { id: 'all', label: 'All' },
              { id: 'today', label: 'Today' },
              { id: '7d', label: '7 days' },
              { id: '30d', label: '30 days' },
            ] as const
          ).map((filter) => {
            const isActive = dateFilter === filter.id;
            return (
              <button
                key={filter.id}
                type="button"
                onClick={() => setDateFilter(filter.id)}
                className={`px-3 py-1 rounded-full text-xs font-sans transition-colors cursor-pointer ${
                  isActive
                    ? 'bg-moss-ink text-oat font-medium shadow-xs'
                    : 'bg-oat/50 text-moss-soft hover:text-moss-ink hover:bg-oat border border-line/60'
                }`}
              >
                {filter.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* History List of Paper Cards */}
      {isLoading ? (
        <div className="py-16 text-center text-sm font-sans text-moss-soft space-y-3">
          <div className="w-6 h-6 mx-auto rounded-full border-2 border-moss-ink border-t-transparent animate-spin" />
          <p>Loading query history...</p>
        </div>
      ) : filteredConversations.length === 0 ? (
        /* Empty State with Serif Message and Chat Button */
        <div className="bg-paper border border-line rounded-3xl p-12 text-center shadow-soft max-w-md mx-auto my-8 space-y-4">
          <div className="w-12 h-12 rounded-2xl bg-oat border border-line mx-auto flex items-center justify-center text-moss-soft">
            <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          </div>
          <h2 className="font-serif text-2xl sm:text-3xl text-moss-ink">
            {search ? 'No matching questions' : 'Your query history is clear'}
          </h2>
          <p className="font-sans text-xs sm:text-sm text-moss-soft leading-relaxed">
            {search
              ? 'Try modifying your search keywords or clearing the active date filter.'
              : 'Ask a natural question about your database in the chat workspace to see your verified SQL queries and answers here.'}
          </p>
          <div className="pt-2">
            <button
              type="button"
              onClick={() => navigate('/app')}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-moss-ink text-oat font-sans text-xs sm:text-sm font-medium hover:bg-moss-ink/90 transition-all shadow-xs cursor-pointer hover:scale-[1.02]"
            >
              <span>Go to Chat</span>
              <span>→</span>
            </button>
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          {filteredConversations.map((item) => {
            const isFailed = item.status === 'FAILED';

            return (
              <div
                key={item.id}
                onClick={() => handleOpenConversation(item.id)}
                className="group relative bg-paper border border-line rounded-2xl p-4 sm:p-5 shadow-soft hover:shadow-warm-soft hover:border-moss-soft/40 transition-all duration-fast cursor-pointer flex flex-col sm:flex-row sm:items-center justify-between gap-4"
              >
                {/* Left: Question title & details */}
                <div className="space-y-1.5 flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <h3 className="font-sans text-sm sm:text-base font-medium text-moss-ink truncate group-hover:text-lilac-deep transition-colors">
                      {item.title}
                    </h3>
                  </div>

                  <div className="flex flex-wrap items-center gap-3 text-xs text-moss-soft font-sans">
                    <span>{formatHistoryTime(item.created_at)}</span>
                    <span>•</span>
                    <Badge
                      variant={isFailed ? 'danger' : 'success'}
                      dot
                    >
                      {isFailed ? 'Failed' : 'Completed'}
                    </Badge>
                    {item.duration_ms > 0 && (
                      <>
                        <span>•</span>
                        <span className="font-mono text-[11px]">
                          {item.duration_ms.toFixed(0)}ms
                        </span>
                      </>
                    )}
                    {item.tokens > 0 && (
                      <>
                        <span>•</span>
                        <span className="font-mono text-[11px]">
                          {item.tokens} tokens
                        </span>
                      </>
                    )}
                  </div>
                </div>

                {/* Right: Hover Actions (Re-run, Save, Delete) */}
                <div
                  className="flex items-center gap-2 opacity-90 sm:opacity-0 sm:group-hover:opacity-100 transition-opacity shrink-0"
                  onClick={(e) => e.stopPropagation()}
                >
                  {/* Re-run button */}
                  <button
                    type="button"
                    onClick={(e) => handleRerun(e, item.title)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-full border border-line bg-oat/70 hover:bg-oat text-moss-ink text-xs font-sans transition-colors cursor-pointer"
                    title="Re-run this question in chat"
                  >
                    <svg className="w-3.5 h-3.5 text-moss-soft" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                    </svg>
                    <span>Re-run</span>
                  </button>

                  {/* Save Question button */}
                  <button
                    type="button"
                    onClick={(e) => handleSaveQuestion(e, item)}
                    className="p-1.5 rounded-full border border-line bg-paper hover:bg-oat text-moss-soft hover:text-moss-ink transition-colors cursor-pointer"
                    title="Pin to Saved Questions"
                    aria-label="Save question"
                  >
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 5a2 2 0 012-2h10a2 2 0 012 2v16l-7-3.5L5 21V5z" />
                    </svg>
                  </button>

                  {/* Delete button (opens modal) */}
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      setDeleteTarget(item);
                    }}
                    className="p-1.5 rounded-full border border-line bg-paper hover:bg-rose/40 hover:text-danger text-moss-soft transition-colors cursor-pointer"
                    title="Delete conversation"
                    aria-label="Delete conversation"
                  >
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                    </svg>
                  </button>
                </div>
              </div>
            );
          })}

          {/* Infinite Scroll Trigger Sentinel */}
          <div ref={loadMoreRef} className="py-4 text-center">
            {isFetchingNextPage && (
              <span className="text-xs font-sans text-moss-soft animate-pulse">
                Loading more history...
              </span>
            )}
          </div>
        </div>
      )}

      {/* Confirmation Modal for Deletion */}
      <Modal
        isOpen={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        title="Delete Conversation?"
        description="Are you sure you want to permanently delete this conversation and its recorded query executions? This action cannot be reversed."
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
              {deleteMutation.isPending ? 'Deleting...' : 'Delete permanently'}
            </button>
          </div>
        }
      >
        {deleteTarget && (
          <div className="p-3 bg-oat/50 rounded-xl border border-line text-xs font-sans text-moss-ink my-2">
            <span className="font-semibold block mb-0.5">Target:</span>
            <p className="truncate italic font-medium">"{deleteTarget.title}"</p>
          </div>
        )}
      </Modal>
    </div>
  );
};

export default History;
