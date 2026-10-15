import React from 'react';

export type StepStatus = 'completed' | 'active' | 'pending' | 'failed';

export interface StepItem {
  id: string;
  title: string;
  description?: string;
  status: StepStatus;
}

export interface StepperProps {
  steps: StepItem[];
  className?: string;
}

const statusStyles: Record<StepStatus, { circle: string; icon: string; text: string }> = {
  // WHY: Lilac represents agent active execution; mint indicates successful completion
  completed: {
    circle: 'bg-mint text-mint-deep border-mint-deep/30',
    icon: '✓',
    text: 'text-moss-ink',
  },
  active: {
    circle: 'bg-lilac text-lilac-deep border-lilac-deep ring-2 ring-lilac-deep/30 animate-pulse',
    icon: '●',
    text: 'text-moss-ink font-semibold',
  },
  pending: {
    circle: 'bg-oat text-moss-soft border-line',
    icon: '○',
    text: 'text-moss-soft',
  },
  failed: {
    circle: 'bg-rose text-danger border-danger/30',
    icon: '✕',
    text: 'text-danger font-semibold',
  },
};

/** Render a linear progress stepper for tracking multi-phase agent state machines. */
export function Stepper({
  steps,
  className = '',
}: StepperProps): React.ReactElement {
  return (
    <div className={`flex flex-col gap-4 ${className}`}>
      {steps.map((step, index) => {
        const style = statusStyles[step.status];
        const isLast = index === steps.length - 1;

        return (
          <div key={step.id} className="relative flex items-start gap-3">
            {/* Connecting vertical line */}
            {!isLast && (
              <div
                className={`absolute left-3.5 top-7 w-0.5 -bottom-3 ${
                  step.status === 'completed' ? 'bg-mint-deep/40' : 'bg-line'
                }`}
              />
            )}

            {/* Status node */}
            <div
              className={`relative z-10 w-7 h-7 rounded-pill border flex items-center justify-center text-xs font-mono font-bold transition-all duration-fast ${style.circle}`}
            >
              {style.icon}
            </div>

            {/* Step content */}
            <div className="flex-1 pt-0.5">
              <h4 className={`text-sm font-sans ${style.text}`}>{step.title}</h4>
              {step.description && (
                <p className="text-xs font-sans text-moss-soft mt-0.5">{step.description}</p>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

export default Stepper;
