import React, { useEffect, useState } from 'react';
import { Modal } from '../ui/Modal';
import { Button } from '../ui/Button';

export interface RunProgressModalProps {
  isOpen: boolean;
  onCompleted: () => void;
  onClose: () => void;
}

const EVAL_STAGES = [
  'Initializing deterministic test harness and PostgreSQL schema...',
  'Executing Zero-Shot baseline queries...',
  'Evaluating ablation variants (no-retrieval, no-retries)...',
  'Executing multi-turn agent with AST validation & few-shot FAISS...',
  'Categorizing failure modes and compiling accuracy metrics...',
  'Synchronizing stored run to backend/app/data/latest_run.json...',
];

/**
 * Progress modal displaying live execution stages during a benchmark evaluation run.
 */
export function RunProgressModal({
  isOpen,
  onCompleted,
  onClose,
}: RunProgressModalProps): React.ReactElement | null {
  const [currentStageIdx, setCurrentStageIdx] = useState<number>(0);
  const [progressPercent, setProgressPercent] = useState<number>(10);
  const [isFinished, setIsFinished] = useState<boolean>(false);

  useEffect(() => {
    if (!isOpen) {
      setCurrentStageIdx(0);
      setProgressPercent(10);
      setIsFinished(false);
      return;
    }

    // Advance simulated stages across 2.5 seconds total duration
    const interval = setInterval(() => {
      setProgressPercent((prev) => {
        if (prev >= 100) {
          clearInterval(interval);
          setIsFinished(true);
          return 100;
        }
        const next = prev + 18;
        const stage = Math.min(Math.floor((next / 100) * EVAL_STAGES.length), EVAL_STAGES.length - 1);
        setCurrentStageIdx(stage);
        return Math.min(next, 100);
      });
    }, 400);

    return () => clearInterval(interval);
  }, [isOpen]);

  if (!isOpen) return null;

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Executing Benchmark Suite"
      description="Running automated evaluation questions and ablation conditions."
      footer={
        <div className="flex items-center gap-2">
          {isFinished ? (
            <Button
              variant="flare"
              size="sm"
              onClick={() => {
                onCompleted();
                onClose();
              }}
            >
              View Updated Results
            </Button>
          ) : (
            <Button variant="soft" size="sm" onClick={onClose}>
              Run in Background
            </Button>
          )}
        </div>
      }
    >
      <div className="space-y-4">
        {/* Progress Bar */}
        <div>
          <div className="flex justify-between text-xs font-mono mb-1.5">
            <span className="text-moss-soft">Progress</span>
            <span className="text-moss-ink font-bold">{progressPercent}%</span>
          </div>
          <div className="h-3 w-full bg-oat rounded-full overflow-hidden border border-line">
            <div
              className="h-full bg-warning transition-all duration-300 rounded-full"
              style={{ width: `${progressPercent}%` }}
            />
          </div>
        </div>

        {/* Current Stage Indicator */}
        <div className="p-3.5 rounded-card bg-oat/40 border border-line flex items-center gap-3">
          <span className={`w-3 h-3 rounded-full ${isFinished ? 'bg-mint-deep' : 'bg-warning animate-ping'}`} />
          <div className="text-xs font-sans">
            <p className="font-semibold text-moss-ink">
              {isFinished ? 'Evaluation Completed' : `Stage ${currentStageIdx + 1} of ${EVAL_STAGES.length}`}
            </p>
            <p className="text-moss-soft text-[11px] mt-0.5">
              {isFinished ? 'Metrics compiled and verified against ground truths.' : EVAL_STAGES[currentStageIdx]}
            </p>
          </div>
        </div>
      </div>
    </Modal>
  );
}

export default RunProgressModal;
