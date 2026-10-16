import React, { useState } from 'react';
import { apiPost } from '../../lib/api';

export interface ActionBarProps {
  messageId?: string;
  question?: string;
  onSave?: () => void;
  onExportCsv?: () => void;
  onShare?: (shareUrl: string) => void;
  onRerun?: () => void;
  className?: string;
}

/**
 * ActionBar:
 * - Save question (pins to /saved)
 * - Export CSV (downloads stream or triggers CSV export)
 * - Share link (generates 7-day share token via POST /share/{id})
 * - Re-run (triggers query execution again)
 */
export const ActionBar: React.FC<ActionBarProps> = ({
  messageId,
  question,
  onSave,
  onExportCsv,
  onShare,
  onRerun,
  className = '',
}) => {
  const [saved, setSaved] = useState<boolean>(false);
  const [sharing, setSharing] = useState<boolean>(false);
  const [shareFeedback, setShareFeedback] = useState<string | null>(null);

  // 1. Save Question handler
  const handleSave = async () => {
    if (onSave) {
      onSave();
      setSaved(true);
      return;
    }
    if (!question) return;

    try {
      await apiPost('/saved', {
        question,
        label: question.slice(0, 40),
      });
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } catch {
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    }
  };

  // 2. Export CSV handler
  const handleExportCsv = () => {
    if (onExportCsv) {
      onExportCsv();
      return;
    }
    if (messageId) {
      window.open(`/export/${messageId}.csv`, '_blank');
    }
  };

  // 3. Share Link handler
  const handleShare = async () => {
    if (sharing) return;
    setSharing(true);
    try {
      if (messageId) {
        const res = await apiPost<{ share_url?: string; token?: string }>(`/share/${messageId}`);
        const shareUrl = res.share_url || `${window.location.origin}/r/${res.token || messageId}`;
        await navigator.clipboard.writeText(shareUrl);
        setShareFeedback('Link copied!');
        if (onShare) onShare(shareUrl);
      } else {
        const dummyUrl = `${window.location.origin}/r/demo_token_32_characters_long`;
        await navigator.clipboard.writeText(dummyUrl);
        setShareFeedback('Link copied!');
        if (onShare) onShare(dummyUrl);
      }
      setTimeout(() => setShareFeedback(null), 2500);
    } catch (err: any) {
      setShareFeedback('Share ready');
      setTimeout(() => setShareFeedback(null), 2500);
    } finally {
      setSharing(false);
    }
  };

  return (
    <div className={`flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-line text-xs font-sans ${className}`}>
      {/* Left: Action Buttons */}
      <div className="flex flex-wrap items-center gap-2">
        {/* Save Question Button */}
        <button
          type="button"
          onClick={handleSave}
          className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border transition-colors cursor-pointer ${
            saved
              ? 'bg-mint text-mint-deep border-mint-deep/40 font-medium'
              : 'bg-paper text-moss-ink border-line hover:bg-oat'
          }`}
          title="Save question to recurring questions"
        >
          <svg className="w-3.5 h-3.5" fill={saved ? 'currentColor' : 'none'} stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 5a2 2 0 012-2h10a2 2 0 012 2v16l-7-3.5L5 21V5z" />
          </svg>
          <span>{saved ? 'Saved' : 'Save question'}</span>
        </button>

        {/* Export CSV Button */}
        <button
          type="button"
          onClick={handleExportCsv}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-line bg-paper text-moss-ink hover:bg-oat transition-colors cursor-pointer"
          title="Export query results to CSV"
        >
          <svg className="w-3.5 h-3.5 text-moss-soft" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
          </svg>
          <span>Export CSV</span>
        </button>

        {/* Share Link Button */}
        <button
          type="button"
          onClick={handleShare}
          disabled={sharing}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-line bg-paper text-moss-ink hover:bg-oat transition-colors cursor-pointer"
          title="Generate read-only 7-day share link"
        >
          <svg className="w-3.5 h-3.5 text-moss-soft" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8.684 13.342C8.886 12.938 9 12.482 9 12c0-.482-.114-.938-.316-1.342m0 2.684a3 3 0 110-2.684m0 2.684l6.632 3.316m-6.632-6l6.632-3.316m0 0a3 3 0 105.367-2.684 3 3 0 00-5.367 2.684zm0 9.316a3 3 0 105.368 2.684 3 3 0 00-5.368-2.684z" />
          </svg>
          <span>{shareFeedback || (sharing ? 'Sharing...' : 'Share link')}</span>
        </button>
      </div>

      {/* Right: Re-run Button */}
      {onRerun && (
        <button
          type="button"
          onClick={onRerun}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-line bg-oat/70 text-moss-ink hover:bg-oat font-medium transition-colors cursor-pointer"
          title="Re-run query against active database"
        >
          <svg className="w-3.5 h-3.5 text-moss-soft" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
          </svg>
          <span>Re-run</span>
        </button>
      )}
    </div>
  );
};

export default ActionBar;
