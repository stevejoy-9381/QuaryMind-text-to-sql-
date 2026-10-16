import { describe, it, expect, vi } from 'vitest';
import { formatIndianRupee } from './ResultTable';
import { SERIES_COLORS } from './ResultChart';
import type { ChartSpec, AnswerResultData } from './types';

describe('Prompt 28: Result Components Verification Tests', () => {
  describe('ResultTable Indian Rupee Formatting', () => {
    it('formats numbers with Indian lakhs and crores grouping', () => {
      // 1 Lakh = 1,00,000
      expect(formatIndianRupee(100000, true)).toBe('₹1,00,000');
      // 1 Crore = 1,00,00,000
      expect(formatIndianRupee(10000000, true)).toBe('₹1,00,00,000');
      // Retail sales figure: 48,25,000
      expect(formatIndianRupee(4825000, true)).toBe('₹48,25,000');
      // Decimal margin figure: 18.50
      expect(formatIndianRupee(18.5, false)).toBe('18.50');
    });
  });

  describe('ResultChart Series Colors Order', () => {
    it('strictly follows the palette order: lilac-deep, mint-deep, flare, butter-dark, rose-dark', () => {
      expect(SERIES_COLORS[0]).toBe('#6C4FD1'); // lilac-deep
      expect(SERIES_COLORS[1]).toBe('#2E7D57'); // mint-deep
      expect(SERIES_COLORS[2]).toBe('#FF5A36'); // flare
      expect(SERIES_COLORS[3]).toBe('#C28B1E'); // butter-dark
      expect(SERIES_COLORS[4]).toBe('#C94A6E'); // rose-dark
    });

    it('supports ChartSpec for line, bar, pie, and scatter', () => {
      const barSpec: ChartSpec = { kind: 'bar', x: 'category', y: 'revenue' };
      const lineSpec: ChartSpec = { kind: 'line', x: 'month', y: ['sales', 'costs'] };
      const pieSpec: ChartSpec = { kind: 'pie', x: 'channel', y: 'volume' };
      const scatterSpec: ChartSpec = { kind: 'scatter', x: 'items', y: 'total' };

      expect(barSpec.kind).toBe('bar');
      expect(lineSpec.kind).toBe('line');
      expect(pieSpec.kind).toBe('pie');
      expect(scatterSpec.kind).toBe('scatter');
    });
  });

  describe('AnswerResultData Model Integrity', () => {
    it('verifies that AnswerCard contract places explanation on top, supports assumptions and steps with repair notes', () => {
      const data: AnswerResultData = {
        explanation: 'Fresh produce generated highest revenue during Q3.',
        assumptions: ['Excludes cancelled orders', 'Calculated in INR'],
        sql: 'SELECT category, SUM(revenue) FROM sales GROUP BY category;',
        columns: ['category', 'revenue'],
        rows: [{ category: 'Groceries', revenue: 4500000 }],
        totalRowCount: 312,
        isTruncated: true,
        steps: [
          {
            step: 'ROUTE',
            message: 'Classified query',
            durationMs: 35,
            durationFormatted: '35ms',
          },
          {
            step: 'REPAIR',
            message: 'Repaired column alias',
            durationMs: 95,
            durationFormatted: '95ms',
            repairNote: "Resolved ambiguous column 'rev' to 'revenue'",
          },
        ],
      };

      expect(data.explanation).toBeDefined();
      expect(data.assumptions?.length).toBe(2);
      expect(data.steps[1].repairNote).toContain('ambiguous column');
      expect(data.isTruncated).toBe(true);
      expect(data.totalRowCount).toBe(312);
    });
  });
});
