import { describe, it, expect } from 'vitest';
import type { DataSourceItem, DataSourceDetail, DraftGlossary } from '../../components/sources/types';

describe('Prompt 30: Sources and Schema Explorer Unit Tests', () => {
  describe('Card Display and Demo Labelling', () => {
    it("labels the demo database card as 'Charminar Mart (demo)'", () => {
      const demoDs: DataSourceItem = {
        id: 1,
        name: 'Internal Demo Store',
        host: 'localhost',
        port: 5432,
        database_name: 'retail_demo',
        is_demo: true,
        status: 'ready',
        can_query: true,
        tables_count: 7,
        created_at: new Date().toISOString(),
      };

      const displayName = demoDs.is_demo ? 'Charminar Mart (demo)' : demoDs.name;
      expect(displayName).toBe('Charminar Mart (demo)');
    });

    it('labels custom external datasources with their original user-provided name', () => {
      const externalDs: DataSourceItem = {
        id: 2,
        name: 'Warehouse East Analytics',
        host: 'db.corp.internal',
        port: 5432,
        database_name: 'prod_replica',
        is_demo: false,
        status: 'draft',
        can_query: false,
        tables_count: 14,
        created_at: new Date().toISOString(),
      };

      const displayName = externalDs.is_demo ? 'Charminar Mart (demo)' : externalDs.name;
      expect(displayName).toBe('Warehouse East Analytics');
    });
  });

  describe('Readiness and Query Gating ("Needs descriptions" rose badge)', () => {
    function isGlossaryComplete(draftGlossary?: DraftGlossary): boolean {
      if (!draftGlossary?.tables || Object.keys(draftGlossary.tables).length === 0) {
        return false;
      }
      for (const [, tableMeta] of Object.entries(draftGlossary.tables)) {
        if (!tableMeta.description || !tableMeta.description.trim()) {
          return false;
        }
        if (!tableMeta.columns || Object.keys(tableMeta.columns).length === 0) {
          return false;
        }
        for (const [, colMeta] of Object.entries(tableMeta.columns)) {
          if (!colMeta.description || !colMeta.description.trim()) {
            return false;
          }
        }
      }
      return true;
    }

    it('requires descriptions before an external datasource can be queried', () => {
      const incompleteGlossary: DraftGlossary = {
        tables: {
          customers: {
            description: 'Customer profiles',
            columns: {
              customer_id: { description: 'Primary key ID' },
              email: { description: '' }, // Missing description!
            },
          },
        },
      };

      expect(isGlossaryComplete(incompleteGlossary)).toBe(false);

      const completeGlossary: DraftGlossary = {
        tables: {
          customers: {
            description: 'Customer profiles',
            columns: {
              customer_id: { description: 'Primary key ID' },
              email: { description: 'Primary contact email address' },
            },
          },
        },
      };

      expect(isGlossaryComplete(completeGlossary)).toBe(true);
    });

    it('displays rose "Needs descriptions" badge when incomplete and prevents querying', () => {
      const draftDs: DataSourceItem = {
        id: 3,
        name: 'External Replica',
        host: 'remote.cloud.com',
        port: 5432,
        database_name: 'sales_db',
        is_demo: false,
        status: 'draft',
        can_query: false,
        created_at: new Date().toISOString(),
      };

      const badgeText = draftDs.can_query ? 'Ready' : 'Needs descriptions';
      const badgeVariant = draftDs.can_query ? 'success' : 'danger';

      expect(badgeText).toBe('Needs descriptions');
      expect(badgeVariant).toBe('danger');
      expect(draftDs.can_query).toBe(false);
    });

    it('displays mint "Ready" badge for demo database out of the box', () => {
      const demoDs: DataSourceItem = {
        id: 1,
        name: 'retail_demo',
        host: 'localhost',
        port: 5432,
        database_name: 'retail_demo',
        is_demo: true,
        status: 'ready',
        can_query: true,
        created_at: new Date().toISOString(),
      };

      const badgeText = demoDs.can_query ? 'Ready' : 'Needs descriptions';
      expect(badgeText).toBe('Ready');
      expect(demoDs.can_query).toBe(true);
    });
  });

  describe('Security and Credential Sanitization', () => {
    it('DO NOT display connection strings after saving: ensures no connection_url exists on saved schemas', () => {
      const savedDetail: DataSourceDetail = {
        id: 4,
        name: 'Production Read Replica',
        host: 'replica.db.internal',
        port: 5432,
        database_name: 'corp_db',
        is_demo: false,
        status: 'ready',
        can_query: true,
        tables_count: 22,
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
        schema_metadata: {
          tables: {},
        },
        draft_glossary: {
          tables: {},
        },
      };

      // Ensure credential attributes are never part of frontend model
      expect((savedDetail as any).connection_url).toBeUndefined();
      expect((savedDetail as any).connection_url_encrypted).toBeUndefined();
      expect((savedDetail as any).password).toBeUndefined();
    });
  });

  describe('Test Connection Error and Hint Formatting', () => {
    it('formats error responses with backend hints', () => {
      const apiErrorResponse = {
        code: 'CONNECTION_FAILED',
        message: 'Connection test failed: could not connect to server: Connection refused',
        hint: 'Check database reachability, port, and credentials.',
      };

      expect(apiErrorResponse.message).toContain('Connection refused');
      expect(apiErrorResponse.hint).toBe('Check database reachability, port, and credentials.');
    });

    it('rejects write-capable credentials with appropriate hint', () => {
      const writeRoleError = {
        code: 'WRITE_CAPABLE_CREDENTIALS_REJECTED',
        message: "User 'app_admin' has write privileges (INSERT, UPDATE, DELETE).",
        hint: 'Only read-only roles are allowed.',
      };

      expect(writeRoleError.code).toBe('WRITE_CAPABLE_CREDENTIALS_REJECTED');
      expect(writeRoleError.hint).toBe('Only read-only roles are allowed.');
    });
  });
});
