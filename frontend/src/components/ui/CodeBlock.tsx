import React, { useState } from 'react';

export interface CodeBlockProps {
  code: string;
  language?: string;
  title?: string;
  className?: string;
}

/** Render formatted code using JetBrains Mono typography and a native clipboard copy action. */
export function CodeBlock({
  code,
  language = 'sql',
  title,
  className = '',
}: CodeBlockProps): React.ReactElement {
  const [copied, setCopied] = useState(false);

  // WHY: Clipboard action provides clear 2-second visual confirmation without toast clutter
  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Fallback if clipboard API unavailable
    }
  };

  return (
    <div className={`rounded-input border border-line bg-paper overflow-hidden text-moss-ink ${className}`}>
      <div className="flex items-center justify-between px-4 py-2 border-b border-line bg-oat/50 text-xs">
        <span className="font-mono text-moss-soft font-medium uppercase tracking-wider">
          {title || language}
        </span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1 text-xs font-sans text-moss-soft hover:text-moss-ink px-2 py-0.5 rounded-sm hover:bg-paper transition-colors"
          aria-label="Copy code to clipboard"
        >
          {copied ? '✓ Copied' : 'Copy'}
        </button>
      </div>
      <pre className="p-4 overflow-x-auto text-xs font-mono leading-relaxed bg-paper">
        <code>{code}</code>
      </pre>
    </div>
  );
}

export default CodeBlock;
