import React, { useRef, useImperativeHandle, forwardRef, useEffect } from 'react';

export interface ComposerProps {
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  onStop: () => void;
  isStreaming: boolean;
  disabled?: boolean;
  placeholder?: string;
}

export interface ComposerHandle {
  focus: () => void;
  setValueAndFocus: (text: string) => void;
}

/**
 * Fixed bottom composer:
 * - 24px radius paper card (rounded-[24px])
 * - Auto-growing textarea
 * - Ink send button (flare is strictly NOT used here)
 * - Stop button while streaming
 * - Shortcuts: Enter to send, Shift+Enter for newline
 */
export const Composer = forwardRef<ComposerHandle, ComposerProps>(
  (
    {
      value,
      onChange,
      onSend,
      onStop,
      isStreaming,
      disabled = false,
      placeholder = 'Ask a question about your data (e.g., "Top 5 products by margin")...',
    },
    ref
  ) => {
    const textareaRef = useRef<HTMLTextAreaElement>(null);

    // Auto-adjust height based on content
    useEffect(() => {
      const textarea = textareaRef.current;
      if (!textarea) return;
      textarea.style.height = 'auto';
      const scrollHeight = textarea.scrollHeight;
      const maxHeight = 160; // Max ~6 lines
      textarea.style.height = `${Math.min(scrollHeight, maxHeight)}px`;
    }, [value]);

    useImperativeHandle(ref, () => ({
      focus: () => {
        if (textareaRef.current) {
          textareaRef.current.focus();
        }
      },
      setValueAndFocus: (text: string) => {
        onChange(text);
        setTimeout(() => {
          if (textareaRef.current) {
            textareaRef.current.focus();
            textareaRef.current.setSelectionRange(text.length, text.length);
          }
        }, 50);
      },
    }));

    const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        if (!isStreaming && value.trim() && !disabled) {
          onSend();
        }
      }
    };

    return (
      <div className="fixed bottom-6 inset-x-0 z-20 px-4 pointer-events-none">
        <div className="max-w-[820px] mx-auto pointer-events-auto">
          <div className="bg-paper border border-line shadow-card rounded-[24px] p-2.5 sm:p-3 transition-all focus-within:border-moss-soft/60 focus-within:shadow-soft">
            <div className="flex items-end gap-2.5">
              <textarea
                ref={textareaRef}
                rows={1}
                value={value}
                onChange={(e) => onChange(e.target.value)}
                onKeyDown={handleKeyDown}
                disabled={disabled}
                placeholder={placeholder}
                aria-label="Ask a question"
                className="flex-1 max-h-40 min-h-[44px] py-2 px-3.5 bg-transparent resize-none text-moss-ink text-sm sm:text-base font-sans placeholder:text-moss-soft/70 focus:outline-none leading-relaxed"
              />

              <div className="flex items-center gap-2 pb-1 shrink-0">
                {/* Streaming Stop Button */}
                {isStreaming ? (
                  <button
                    type="button"
                    onClick={onStop}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full bg-rose/30 text-danger border border-danger/40 hover:bg-rose/50 font-sans text-xs font-semibold transition-all cursor-pointer shadow-xs focus-visible:ring-2 focus-visible:ring-offset-1 focus-visible:ring-danger focus:outline-none"
                    title="Stop streaming response"
                    aria-label="Stop generating"
                  >
                    <span className="w-2.5 h-2.5 rounded-xs bg-danger" />
                    <span>Stop</span>
                  </button>
                ) : (
                  /* INK SEND BUTTON (flare is strictly NOT used here) */
                  <button
                    type="button"
                    onClick={onSend}
                    disabled={disabled || !value.trim()}
                    className={`inline-flex items-center justify-center gap-1 px-4 py-2.5 rounded-full font-sans text-xs sm:text-sm font-medium transition-all shadow-xs focus-visible:ring-2 focus-visible:ring-offset-1 focus-visible:ring-moss-ink focus:outline-none ${
                      !value.trim() || disabled
                        ? 'bg-oat text-moss-soft/60 cursor-not-allowed border border-line'
                        : 'bg-moss-ink text-oat hover:bg-moss-ink/90 cursor-pointer hover:scale-[1.02] active:scale-[0.98]'
                    }`}
                    aria-label="Send question"
                  >
                    <span>Send</span>
                    <svg className="w-3.5 h-3.5 ml-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14 5l7 7m0 0l-7 7m7-7H3" />
                    </svg>
                  </button>
                )}
              </div>
            </div>

            <div className="flex items-center justify-between px-3 pt-1 text-[11px] text-moss-soft font-sans border-t border-line/40 mt-1">
              <span>
                <kbd className="px-1.5 py-0.5 bg-oat rounded text-[10px] font-mono border border-line">Enter</kbd> to send,{' '}
                <kbd className="px-1.5 py-0.5 bg-oat rounded text-[10px] font-mono border border-line">Shift+Enter</kbd> for newline
              </span>
              <span className="hidden sm:inline text-moss-soft/80">
                Oat Studio Verified Query Engine
              </span>
            </div>
          </div>
        </div>
      </div>
    );
  }
);

Composer.displayName = 'Composer';

export default Composer;
