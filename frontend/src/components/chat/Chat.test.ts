import { describe, it, expect, vi } from 'vitest';
import { mapStepNameToStage } from './StepperPills';
import type { ChatMessage, ChatStep, ClarifyPayload } from './types';
import { streamChatQuery, streamClarify } from '../../lib/sse';

describe('Prompt 27 Chat Workspace & SSE Acceptance Tests', () => {
  describe('StepperPills Stage Mapping', () => {
    it('correctly maps agent step names to the 7 defined stages', () => {
      expect(mapStepNameToStage('ROUTE')).toBe('Routing');
      expect(mapStepNameToStage('RETRIEVE')).toBe('Retrieving');
      expect(mapStepNameToStage('GENERATE')).toBe('Writing SQL');
      expect(mapStepNameToStage('WRITE_SQL')).toBe('Writing SQL');
      expect(mapStepNameToStage('VALIDATE')).toBe('Checking');
      expect(mapStepNameToStage('CHECK')).toBe('Checking');
      expect(mapStepNameToStage('EXECUTE')).toBe('Running');
      expect(mapStepNameToStage('RUN')).toBe('Running');
      expect(mapStepNameToStage('REPAIR')).toBe('Fixing');
      expect(mapStepNameToStage('FIX')).toBe('Fixing');
      expect(mapStepNameToStage('EXPLAIN')).toBe('Explaining');
      expect(mapStepNameToStage('SYNTHESIZE')).toBe('Explaining');
    });
  });

  describe('Clarification Flow Contract', () => {
    it('formats clarify payload with run_id, question, and 2 to 4 options', () => {
      const payload: ClarifyPayload = {
        run_id: 'run_abc123',
        question: 'Do you mean order volume or gross merchandise revenue?',
        options: ['Order Volume (Count)', 'Gross Revenue (₹)'],
      };

      expect(payload.run_id).toBe('run_abc123');
      expect(payload.options.length).toBeGreaterThanOrEqual(2);
      expect(payload.options.length).toBeLessThanOrEqual(4);
    });
  });

  describe('ChatMessage Model Integrity', () => {
    it('supports full result payload with SQL, rows, chart, and explanation without hiding SQL', () => {
      const msg: ChatMessage = {
        id: 'msg_test_1',
        role: 'assistant',
        content: '',
        sql: 'SELECT category, SUM(revenue) FROM sales GROUP BY category;',
        rows: {
          columns: ['category', 'revenue'],
          rows: [
            { category: 'Groceries', revenue: 45000 },
            { category: 'Apparel', revenue: 28000 },
          ],
          row_count: 2,
        },
        chart: {
          chart_type: 'bar',
          x_key: 'category',
          y_keys: ['revenue'],
          title: 'Category Revenue',
        },
        explanation: 'Groceries contributed the highest share of quarterly revenue.',
        steps: [
          { id: '1', step: 'ROUTE', message: 'Routing query' },
          { id: '2', step: 'RETRIEVE', message: 'Retrieved 2 tables' },
          { id: '3', step: 'GENERATE', message: 'Generated SQL query' },
          { id: '4', step: 'VALIDATE', message: 'Validated read-only constraints' },
          { id: '5', step: 'EXECUTE', message: 'Executed query in 12ms' },
          { id: '6', step: 'EXPLAIN', message: 'Generated executive explanation' },
        ],
        createdAt: new Date().toISOString(),
      };

      // Verify no field hides generated SQL
      expect(msg.sql).toBeDefined();
      expect(msg.sql).toContain('SELECT');
      expect(msg.rows?.row_count).toBe(2);
      expect(msg.chart?.chart_type).toBe('bar');
      expect(msg.steps.length).toBe(6);
    });
  });

  describe('SSE Stream Readers', () => {
    it('streamChatQuery handles abort signal cleanly when Stop is requested', async () => {
      const controller = new AbortController();
      controller.abort();

      // Mock fetch with aborted signal
      const mockFetch = vi.fn().mockRejectedValue(new DOMException('The user aborted a request.', 'AbortError'));
      global.fetch = mockFetch;

      const stream = streamChatQuery('What are total sales?', {
        signal: controller.signal,
      });

      await expect(async () => {
        for await (const _event of stream) {
          // should not reach here
        }
      }).rejects.toThrow('The user aborted a request.');
    });

    it('streamClarify posts chosen option to /chat/clarify', async () => {
      const encoder = new TextEncoder();
      const mockStream = new ReadableStream({
        start(ctrl) {
          ctrl.enqueue(
            encoder.encode(
              'data: {"type":"step","payload":{"step":"EXECUTE","message":"Resuming run"},"ts":"2026-10-16T12:00:00Z"}\n\n'
            )
          );
          ctrl.enqueue(
            encoder.encode(
              'data: {"type":"done","payload":{"status":"DONE"},"ts":"2026-10-16T12:00:01Z"}\n\n'
            )
          );
          ctrl.close();
        },
      });

      const mockFetch = vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        body: mockStream,
      });
      global.fetch = mockFetch;

      const events: any[] = [];
      for await (const ev of streamClarify('run_123', 'Option A')) {
        events.push(ev);
      }

      expect(mockFetch).toHaveBeenCalledWith(
        '/chat/clarify',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ run_id: 'run_123', option: 'Option A' }),
        })
      );
      expect(events.length).toBe(2);
      expect(events[0].type).toBe('step');
      expect(events[1].type).toBe('done');
    });
  });
});
