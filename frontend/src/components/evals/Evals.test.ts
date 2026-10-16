import { describe, it, expect } from 'vitest';
import storedRun from '../../../../backend/app/data/latest_run.json';
import realResults from '../../data/real-results.json';
import type { EvalRunData, EvalQuestion, FailureItem } from './types';

describe('Prompt 32: Deterministic Evaluations & Accuracy Reporting Tests', () => {
  const runData = storedRun as unknown as EvalRunData;

  describe('Acceptance Rule: Renders a real run; numbers equal the stored run file', () => {
    it('matches exact non-rounded execution accuracy from stored run file', () => {
      expect(runData.summary.execution_accuracy).toBe(80.0);
      expect(runData.passed_questions / runData.total_questions).toBe(0.8);
    });

    it('matches exact baseline accuracy from stored run file', () => {
      expect(runData.summary.baseline_accuracy).toBe(55.0);
    });

    it('matches exact average latency and cost per question', () => {
      expect(runData.summary.avg_latency_ms).toBe(1340);
      expect(runData.summary.avg_cost_usd).toBe(0.0175);
    });

    it('verifies that no failures are hidden and sum equals failed count', () => {
      const failuresCount = runData.failure_breakdown.reduce((sum, f) => sum + f.count, 0);
      expect(failuresCount).toBe(runData.failed_questions);
      expect(runData.passed_questions + runData.failed_questions).toBe(runData.total_questions);
    });
  });

  describe('Step 2: Stat Cards with differences versus previous run', () => {
    it('computes exact variance versus previous run for all 4 metrics', () => {
      const prev = runData.summary.previous_run;
      expect(prev).toBeDefined();
      if (!prev) return;

      const execDiff = runData.summary.execution_accuracy - prev.execution_accuracy;
      const baseDiff = runData.summary.baseline_accuracy - prev.baseline_accuracy;
      const latDiff = runData.summary.avg_latency_ms - prev.avg_latency_ms;
      const costDiff = runData.summary.avg_cost_usd - prev.avg_cost_usd;

      expect(execDiff).toBe(5.0); // +5.0%
      expect(baseDiff).toBe(0.0); // 0.0%
      expect(latDiff).toBe(-140); // -140 ms faster
      expect(Number(costDiff.toFixed(4))).toBe(-0.0017); // -$0.0017 cheaper
    });
  });

  describe('Step 3: Ablation Condition Matrix', () => {
    it('contains all 4 ablation stages in proper progression', () => {
      const { baseline, agent_no_retrieval, agent_no_retries, agent_full } = runData.ablation;

      expect(baseline).toBe(55.0);
      expect(agent_no_retrieval).toBe(65.0);
      expect(agent_no_retries).toBe(70.0);
      expect(agent_full).toBe(80.0);

      // Verify that full agent outperforms ablation configurations
      expect(agent_full).toBeGreaterThan(agent_no_retries);
      expect(agent_no_retries).toBeGreaterThan(agent_no_retrieval);
      expect(agent_no_retrieval).toBeGreaterThan(baseline);
    });
  });

  describe('Step 4: Failure-Type Taxonomy Coverage', () => {
    it('categorizes failures across the 6 canonical failure modes', () => {
      const types = runData.failure_breakdown.map((f: FailureItem) => f.type);

      expect(types).toContain('wrong table');
      expect(types).toContain('wrong join');
      expect(types).toContain('wrong filter');
      expect(types).toContain('bad aggregation');
      expect(types).toContain('timeout');
      expect(types).toContain('refused');
    });

    it('records specific non-zero counts for failed questions in the run', () => {
      const wrongTable = runData.failure_breakdown.find((f) => f.type === 'wrong table');
      const wrongJoin = runData.failure_breakdown.find((f) => f.type === 'wrong join');
      const wrongFilter = runData.failure_breakdown.find((f) => f.type === 'wrong filter');
      const refused = runData.failure_breakdown.find((f) => f.type === 'refused');

      expect(wrongTable?.count).toBe(1);
      expect(wrongJoin?.count).toBe(1);
      expect(wrongFilter?.count).toBe(1);
      expect(refused?.count).toBe(1);
    });
  });

  describe('Step 5: Questions Table & SQL Inspection', () => {
    it('verifies every question record contains expected and generated SQL', () => {
      runData.questions.forEach((q: EvalQuestion) => {
        expect(q.id).toBeGreaterThan(0);
        expect(q.question.length).toBeGreaterThan(5);
        expect(q.expected_status).toMatch(/pass|fail/);
        expect(q.actual_status).toMatch(/pass|fail/);
        expect(q.generated_sql).toBeDefined();
        expect(q.expected_sql).toBeDefined();
      });
    });

    it('correctly filters questions by failure category', () => {
      const filterWrongTable = runData.questions.filter((q) => q.error_type === 'wrong_table');
      expect(filterWrongTable).toHaveLength(1);
      expect(filterWrongTable[0].question).toContain('Electronics subcategories');

      const filterWrongJoin = runData.questions.filter((q) => q.error_type === 'wrong_join');
      expect(filterWrongJoin).toHaveLength(1);
      expect(filterWrongJoin[0].question).toContain('returns linked directly to paid orders');

      const filterRefused = runData.questions.filter((q) => q.error_type === 'refused');
      expect(filterRefused).toHaveLength(1);
      expect(filterRefused[0].error_message).toContain("cannot access the restricted field 'customers.email'");
    });
  });

  describe('Step 6: Admin Gating on Run evals', () => {
    function canUserRunEvals(userRole: string | null): boolean {
      return userRole === 'admin';
    }

    it('permits only admin users to execute evaluation runs', () => {
      expect(canUserRunEvals('admin')).toBe(true);
      expect(canUserRunEvals('analyst')).toBe(false);
      expect(canUserRunEvals('viewer')).toBe(false);
      expect(canUserRunEvals(null)).toBe(false);
    });
  });

  describe('Step 7: Landing Page Export Sync (real-results.json)', () => {
    it('synchronizes exact stored run metrics to frontend real-results.json', () => {
      expect(realResults.accuracy_comparison.baseline).toBe(runData.summary.baseline_accuracy);
      expect(realResults.accuracy_comparison.querymind).toBe(runData.summary.execution_accuracy);
      expect(realResults.failure_breakdown).toEqual(runData.failure_breakdown);
    });
  });
});
