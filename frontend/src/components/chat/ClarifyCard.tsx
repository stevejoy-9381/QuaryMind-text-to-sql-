import React, { useState } from 'react';
import type { ClarifyPayload } from './types';

export interface ClarifyCardProps {
  clarify: ClarifyPayload;
  onSelectOption: (option: string) => void;
  disabled?: boolean;
  className?: string;
}

/**
 * Lilac card rendered when an agent encounters ambiguity and emits a clarify event.
 * Presents 2 to 4 option buttons; clicking an option posts to /chat/clarify to continue the run.
 */
export const ClarifyCard: React.FC<ClarifyCardProps> = ({
  clarify,
  onSelectOption,
  disabled = false,
  className = '',
}) => {
  const [selectedOption, setSelectedOption] = useState<string | null>(null);

  const handleSelect = (option: string) => {
    if (disabled || selectedOption) return;
    setSelectedOption(option);
    onSelectOption(option);
  };

  return (
    <div
      className={`rounded-2xl border border-lilac-deep/40 bg-lilac/25 p-5 shadow-soft text-moss-ink transition-all ${className}`}
      role="region"
      aria-label="Clarification Required"
    >
      <div className="flex items-center gap-2 mb-2">
        <span className="w-2.5 h-2.5 rounded-full bg-lilac-deep animate-ping" />
        <span className="text-xs font-semibold uppercase tracking-wider text-lilac-deep font-mono">
          Clarification Needed
        </span>
      </div>

      <p className="text-base font-sans font-medium text-moss-ink mb-4">
        {clarify.question}
      </p>

      <div className="flex flex-wrap gap-2.5">
        {clarify.options.map((option, idx) => {
          const isSelected = selectedOption === option;
          const isButtonDisabled = disabled || (selectedOption !== null && !isSelected);

          return (
            <button
              key={`${idx}-${option}`}
              type="button"
              disabled={isButtonDisabled}
              onClick={() => handleSelect(option)}
              className={`px-4 py-2 text-sm font-sans rounded-full border transition-all duration-fast text-left ${
                isSelected
                  ? 'bg-lilac-deep text-paper border-lilac-deep shadow-xs'
                  : 'bg-paper text-moss-ink border-lilac-deep/30 hover:bg-paper/90 hover:border-lilac-deep shadow-xs hover:scale-[1.01]'
              } ${isButtonDisabled && !isSelected ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}`}
            >
              {isSelected ? '✓ ' : ''}
              {option}
            </button>
          );
        })}
      </div>
    </div>
  );
};

export default ClarifyCard;
