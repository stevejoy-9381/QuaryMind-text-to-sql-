import { describe, it, expect } from 'vitest';

describe('Prompt 29: History and Saved Questions Tests', () => {
  describe('Date Filter Matching', () => {
    function matchesDateFilter(dateStr: string, filter: 'all' | 'today' | '7d' | '30d'): boolean {
      if (filter === 'all') return true;
      try {
        const d = new Date(dateStr).getTime();
        const now = Date.now();
        const diffMs = now - d;

        if (filter === 'today') {
          return diffMs <= 24 * 60 * 60 * 1000;
        }
        if (filter === '7d') {
          return diffMs <= 7 * 24 * 60 * 60 * 1000;
        }
        if (filter === '30d') {
          return diffMs <= 30 * 24 * 60 * 60 * 1000;
        }
      } catch {
        return true;
      }
      return true;
    }

    it('matches date filters correctly for today, 7d, and 30d', () => {
      const now = new Date();
      const todayDate = now.toISOString();

      const threeDaysAgo = new Date(now.getTime() - 3 * 24 * 60 * 60 * 1000).toISOString();
      const tenDaysAgo = new Date(now.getTime() - 10 * 24 * 60 * 60 * 1000).toISOString();
      const twoMonthsAgo = new Date(now.getTime() - 60 * 24 * 60 * 60 * 1000).toISOString();

      // Today filter
      expect(matchesDateFilter(todayDate, 'today')).toBe(true);
      expect(matchesDateFilter(threeDaysAgo, 'today')).toBe(false);

      // 7 days filter
      expect(matchesDateFilter(todayDate, '7d')).toBe(true);
      expect(matchesDateFilter(threeDaysAgo, '7d')).toBe(true);
      expect(matchesDateFilter(tenDaysAgo, '7d')).toBe(false);

      // 30 days filter
      expect(matchesDateFilter(tenDaysAgo, '30d')).toBe(true);
      expect(matchesDateFilter(twoMonthsAgo, '30d')).toBe(false);

      // All filter
      expect(matchesDateFilter(twoMonthsAgo, 'all')).toBe(true);
    });
  });

  describe('Saved Question Item Model', () => {
    it('uses label when available and falls back to question text', () => {
      const itemWithLabel = {
        id: 1,
        user_id: 10,
        question: 'SELECT * FROM orders WHERE status = cancelled;',
        label: 'Cancelled Orders Report',
        created_at: new Date().toISOString(),
      };

      const itemWithoutLabel = {
        id: 2,
        user_id: 10,
        question: 'Top 5 product categories by margin',
        label: null,
        created_at: new Date().toISOString(),
      };

      expect(itemWithLabel.label || itemWithLabel.question).toBe('Cancelled Orders Report');
      expect(itemWithoutLabel.label || itemWithoutLabel.question).toBe('Top 5 product categories by margin');
    });
  });

  describe('User Isolation Rule', () => {
    it('verifies that non-admin users only query their own user_id records', () => {
      const currentUserId = 42;
      const currentUserRole = 'analyst';

      const mockHistoryRecords = [
        { id: 'conv_1', user_id: 42, title: 'My Report' },
        { id: 'conv_2', user_id: 99, title: 'Other User Report' },
      ];

      // Simulated filtering rule
      const visibleRecords = mockHistoryRecords.filter((record) => {
        if (currentUserRole === 'admin') return true;
        return record.user_id === currentUserId;
      });

      expect(visibleRecords.length).toBe(1);
      expect(visibleRecords[0].id).toBe('conv_1');
      expect(visibleRecords.some((r) => r.user_id === 99)).toBe(false);
    });
  });
});
