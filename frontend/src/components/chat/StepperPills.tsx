import React from 'react';
import type { StepStage, ChatStep } from './types';

const ORDERED_STAGES: StepStage[] = [
  'Routing',
  'Retrieving',
  'Writing SQL',
  'Checking',
  'Running',
  'Fixing',
  'Explaining',
];

export interface StepperPillsProps {
  steps: ChatStep[];
  activeStep?: string;
  isStreaming?: boolean;
  className?: string;
}

/** Map backend step name strings to standardized StepStage pill values */
export function mapStepNameToStage(stepName: string): StepStage {
  const upper = (stepName || '').toUpperCase();
  if (upper.includes('ROUTE')) return 'Routing';
  if (upper.includes('RETRIEVE')) return 'Retrieving';
  if (upper.includes('GENERATE') || upper.includes('WRITE')) return 'Writing SQL';
  if (upper.includes('VALIDATE') || upper.includes('CHECK')) return 'Checking';
  if (upper.includes('EXECUTE') || upper.includes('RUN')) return 'Running';
  if (upper.includes('REPAIR') || upper.includes('FIX')) return 'Fixing';
  if (upper.includes('EXPLAIN') || upper.includes('SYNTH')) return 'Explaining';
  return 'Routing';
}

/**
 * Live Stepper displaying small pills for the 7 agent execution stages:
 * Routing, Retrieving, Writing SQL, Checking, Running, Fixing, Explaining.
 * The current one pulses softly.
 */
export const StepperPills: React.FC<StepperPillsProps> = ({
  steps,
  activeStep,
  isStreaming = false,
  className = '',
}) => {
  // Determine set of visited stages
  const visitedStages = new Set<StepStage>();
  steps.forEach((s) => {
    visitedStages.add(mapStepNameToStage(s.step));
  });

  const currentStage = activeStep ? mapStepNameToStage(activeStep) : undefined;

  // Filter out 'Fixing' unless the agent actually encountered a repair/fix step
  const stagesToRender = ORDERED_STAGES.filter((stage) => {
    if (stage === 'Fixing') {
      return visitedStages.has('Fixing');
    }
    return true;
  });

  return (
    <div
      role="status"
      aria-live="polite"
      className={`flex flex-wrap items-center gap-1.5 py-1.5 ${className}`}
      aria-label="Agent execution steps"
    >
      {stagesToRender.map((stage) => {
        const isCurrent = isStreaming && currentStage === stage;
        const isCompleted = visitedStages.has(stage) && (!isStreaming || currentStage !== stage);

        let pillClasses = 'bg-oat/70 text-moss-soft border-line/60';
        let icon: React.ReactNode = null;

        if (isCurrent) {
          // WHY: Active step pulses softly with lilac accent per prompt spec
          pillClasses =
            'bg-lilac text-lilac-deep border-lilac-deep/40 ring-2 ring-lilac-deep/30 animate-pulse font-medium shadow-xs';
          icon = <span className="inline-block w-1.5 h-1.5 rounded-full bg-lilac-deep mr-1" />;
        } else if (isCompleted) {
          pillClasses =
            'bg-mint/40 text-moss-ink border-mint-deep/30 font-medium';
          icon = <span className="mr-1 text-[10px] text-mint-deep font-bold">✓</span>;
        }

        return (
          <span
            key={stage}
            className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs border transition-all duration-fast ${pillClasses}`}
          >
            {icon}
            {stage}
          </span>
        );
      })}
    </div>
  );
};

export default StepperPills;
