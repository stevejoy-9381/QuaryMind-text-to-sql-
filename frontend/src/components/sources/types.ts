export interface DataSourceItem {
  id: number;
  name: string;
  host: string;
  port: number;
  database_name: string;
  is_demo: boolean;
  status: string;
  can_query: boolean;
  tables_count?: number;
  created_at: string;
  updated_at?: string;
}

export interface ColumnMetadata {
  name: string;
  type: string;
  nullable: boolean;
  position?: number;
}

export interface ForeignKeyMetadata {
  column: string;
  references_table: string;
  references_column: string;
}

export interface TableMetadata {
  columns: ColumnMetadata[];
  primary_keys: string[];
  foreign_keys: ForeignKeyMetadata[];
}

export interface GlossaryColumnMeta {
  description: string;
  data_type?: string;
  sample_values?: (string | number)[];
  synonyms?: string[];
}

export interface GlossaryTableMeta {
  description: string;
  columns: Record<string, GlossaryColumnMeta>;
}

export interface DraftGlossary {
  tables: Record<string, GlossaryTableMeta>;
}

export interface DataSourceDetail extends DataSourceItem {
  schema_metadata?: {
    tables: Record<string, TableMetadata>;
  };
  draft_glossary?: DraftGlossary;
}

export interface TestConnectionResult {
  status: string;
  latency_ms: number;
  read_only: boolean;
  tables_count: number;
  database: string;
}
