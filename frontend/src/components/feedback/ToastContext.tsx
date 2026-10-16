import React, { createContext, useContext, useState, useCallback } from 'react';
import { Toast, type ToastType } from '../ui/Toast';

export interface ToastItem {
  id: string;
  type: ToastType;
  title: string;
  message?: string;
}

export interface ToastContextValue {
  showToast: (type: ToastType, title: string, message?: string) => void;
  save: (message?: string) => void;
  delete: (message?: string) => void;
  copy: (message?: string) => void;
  error: (title: string, message?: string) => void;
  dismissToast: (id: string) => void;
}

const ToastContext = createContext<ToastContextValue | undefined>(undefined);

/**
 * Toast notification provider supporting save, delete, copy, and error alerts.
 */
export function ToastProvider({ children }: { children: React.ReactNode }): React.ReactElement {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const showToast = useCallback((type: ToastType, title: string, message?: string) => {
    const id = `toast_${Date.now()}_${Math.random().toString(36).substring(2, 7)}`;
    setToasts((prev) => [...prev, { id, type, title, message }]);

    // Auto-dismiss after 3.5 seconds
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3500);
  }, []);

  const save = useCallback((message = 'Your changes have been saved.') => {
    showToast('success', 'Saved Successfully', message);
  }, [showToast]);

  const deleteToast = useCallback((message = 'The item has been removed.') => {
    showToast('danger', 'Deleted', message);
  }, [showToast]);

  const copy = useCallback((message = 'Copied to clipboard.') => {
    showToast('info', 'Copied', message);
  }, [showToast]);

  const error = useCallback((title: string, message?: string) => {
    showToast('danger', title, message);
  }, [showToast]);

  return (
    <ToastContext.Provider
      value={{
        showToast,
        save,
        delete: deleteToast,
        copy,
        error,
        dismissToast,
      }}
    >
      {children}
      {/* Toast Notification Container */}
      <div
        role="region"
        aria-live="polite"
        aria-label="Notification Alerts"
        className="fixed bottom-5 right-5 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none"
      >
        {toasts.map((t) => (
          <div key={t.id} className="pointer-events-auto transition-all animate-fade-in">
            <Toast
              type={t.type}
              title={t.title}
              message={t.message}
              onDismiss={() => dismissToast(t.id)}
            />
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

/** Hook accessing toast notifications. */
export function useToast(): ToastContextValue {
  const context = useContext(ToastContext);
  if (!context) {
    throw new Error('useToast must be used within a ToastProvider');
  }
  return context;
}
