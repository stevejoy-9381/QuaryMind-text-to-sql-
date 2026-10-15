import React, { useEffect } from 'react';

export interface ModalProps {
  isOpen: boolean;
  onClose: () => void;
  title?: string;
  description?: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
}

/** Render a dialog overlay adhering to 420ms panel motion and card radius. */
export function Modal({
  isOpen,
  onClose,
  title,
  description,
  children,
  footer,
}: ModalProps): React.ReactElement | null {
  useEffect(() => {
    // WHY: Dismiss modal when user presses Escape key
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isOpen) {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-moss-ink/40 backdrop-blur-sm transition-opacity duration-panel"
        onClick={onClose}
        aria-hidden="true"
      />

      {/* Modal Card */}
      <div
        role="dialog"
        aria-modal="true"
        className="relative w-full max-w-lg bg-paper border border-line rounded-card p-6 shadow-soft z-10 transition-all duration-panel"
      >
        <div className="flex items-start justify-between pb-3 border-b border-line">
          <div>
            {title && <h2 className="font-heading text-2xl font-normal text-moss-ink">{title}</h2>}
            {description && <p className="text-sm font-sans text-moss-soft mt-1">{description}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-input text-moss-soft hover:text-moss-ink hover:bg-oat transition-colors"
            aria-label="Close dialog"
          >
            ✕
          </button>
        </div>

        <div className="py-4 font-sans text-base text-moss-ink">
          {children}
        </div>

        {footer && (
          <div className="pt-3 border-t border-line flex items-center justify-end gap-3">
            {footer}
          </div>
        )}
      </div>
    </div>
  );
}

export default Modal;
