import React, { useState, useEffect } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useAuth } from '../../lib/auth';
import { apiGet } from '../../lib/api';
import {
  DataSourceCard,
  SchemaExplorer,
  AddDataSourceModal,
  type DataSourceItem,
  type DataSourceDetail,
} from '../../components/sources';

/**
 * /app/sources:
 * 1. Mint header panel; cards per datasource (name, type, status badge, tables count).
 *    The demo database card is labelled 'Charminar Mart (demo)'.
 * 2. Schema explorer: left tree of tables, right panel with columns, types, descriptions,
 *    sample values; admins can edit descriptions inline (saved to the glossary draft).
 * 3. 'Add datasource' Modal (admin only) with name and read-only connection string,
 *    a Test connection button with clear success or error, and warning text about read-only credentials.
 * 4. Datasources with missing descriptions show a rose 'Needs descriptions' badge and cannot be queried.
 * 5. DO NOT display connection strings after saving.
 */
export const Sources: React.FC = () => {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const queryClient = useQueryClient();

  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [isAddModalOpen, setIsAddModalOpen] = useState<boolean>(false);

  // 1. Fetch all configured datasources
  const {
    data: datasources = [],
    isLoading: isLoadingSources,
    refetch: refetchSources,
  } = useQuery<DataSourceItem[]>({
    queryKey: ['datasources'],
    queryFn: async () => {
      return apiGet<DataSourceItem[]>('/datasources');
    },
  });

  // Automatically select the demo database or first available database
  useEffect(() => {
    if (!selectedId && datasources.length > 0) {
      const demoDs = datasources.find((d) => d.is_demo);
      setSelectedId(demoDs ? demoDs.id : datasources[0].id);
    }
  }, [datasources, selectedId]);

  // 2. Fetch detailed schema & glossary for the selected datasource
  const {
    data: selectedDetail,
    isLoading: isLoadingDetail,
    refetch: refetchDetail,
  } = useQuery<DataSourceDetail>({
    queryKey: ['datasource-schema', selectedId],
    queryFn: async () => {
      if (!selectedId) throw new Error('No datasource selected');
      return apiGet<DataSourceDetail>(`/datasources/${selectedId}/schema`);
    },
    enabled: selectedId !== null,
  });

  const handleGlossaryUpdated = (updated: DataSourceDetail) => {
    queryClient.setQueryData(['datasource-schema', selectedId], updated);
    // Also refetch list in case status/can_query flipped
    refetchSources();
  };

  const handleNewDataSourceCreated = (newDs: DataSourceDetail) => {
    refetchSources();
    setSelectedId(newDs.id);
  };

  const activeDs = datasources.find((d) => d.id === selectedId);

  return (
    <div className="space-y-8 max-w-7xl mx-auto pb-12">
      {/* 1. Mint Header Panel */}
      <section className="bg-mint/30 dark:bg-mint/15 border border-mint-deep/20 rounded-3xl p-6 sm:p-8 flex flex-col md:flex-row md:items-center justify-between gap-6 shadow-soft">
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-mint-deep animate-pulse" />
            <span className="text-xs font-mono uppercase tracking-wider text-mint-deep font-semibold">
              Data Engine & Sources
            </span>
          </div>
          <h1 className="font-heading text-3xl sm:text-4xl text-moss-ink tracking-tight">
            Data Sources
          </h1>
          <p className="text-xs sm:text-sm font-sans text-moss-soft max-w-xl leading-relaxed">
            Inspect verified database schemas, maintain data dictionaries and glossary descriptions,
            and connect read-only PostgreSQL data sources.
          </p>
        </div>

        {/* Admin only 'Add datasource' button */}
        {isAdmin && (
          <button
            type="button"
            id="add-datasource-button"
            onClick={() => setIsAddModalOpen(true)}
            className="self-start md:self-auto px-5 py-2.5 rounded-full bg-moss-ink text-oat text-xs font-sans font-medium hover:bg-moss-ink/90 transition-all shadow-soft flex items-center gap-2 cursor-pointer shrink-0"
          >
            <span className="text-base leading-none font-bold">+</span>
            <span>Add datasource</span>
          </button>
        )}
      </section>

      {/* 2. Datasources Cards Grid */}
      <section className="space-y-4">
        <div className="flex items-center justify-between px-1">
          <div className="flex items-center gap-2">
            <h2 className="font-heading text-xl text-moss-ink">Connected Databases</h2>
            <span className="text-xs font-mono text-moss-soft bg-paper px-2 py-0.5 rounded-full border border-line">
              {datasources.length}
            </span>
          </div>
          <span className="text-xs font-sans text-moss-soft hidden sm:inline">
            Select a database card to explore its schema
          </span>
        </div>

        {isLoadingSources ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {[1, 2].map((i) => (
              <div
                key={i}
                className="bg-paper border border-line rounded-2xl p-5 h-40 animate-pulse flex flex-col justify-between"
              >
                <div className="space-y-2">
                  <div className="h-5 bg-oat rounded-md w-2/3" />
                  <div className="h-3 bg-oat rounded-md w-1/2" />
                </div>
                <div className="h-4 bg-oat rounded-md w-1/3" />
              </div>
            ))}
          </div>
        ) : datasources.length === 0 ? (
          <div className="bg-paper border border-line rounded-2xl p-8 text-center space-y-3">
            <p className="font-heading text-xl text-moss-ink">No data sources configured</p>
            <p className="text-xs font-sans text-moss-soft max-w-md mx-auto">
              {isAdmin
                ? 'Click "Add datasource" above to configure your first read-only PostgreSQL connection.'
                : 'Please ask an administrator to configure data sources for this workspace.'}
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {datasources.map((ds) => (
              <DataSourceCard
                key={ds.id}
                datasource={ds}
                isSelected={ds.id === selectedId}
                onSelect={(item) => setSelectedId(item.id)}
              />
            ))}
          </div>
        )}
      </section>

      {/* 3. Schema Explorer for Selected Datasource */}
      <section className="space-y-4 pt-2">
        <div className="flex items-center justify-between px-1">
          <div>
            <h2 className="font-heading text-2xl text-moss-ink">Schema Explorer</h2>
            <p className="text-xs font-sans text-moss-soft mt-0.5">
              {activeDs?.is_demo
                ? 'Charminar Mart (demo) — Complete retail database with product categories, orders, and stores.'
                : activeDs
                ? `Exploring database: ${activeDs.name}`
                : 'Select a data source above to explore its schema.'}
            </p>
          </div>
          {activeDs && !activeDs.can_query && (
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-rose/25 border border-danger/30 text-xs font-sans text-danger font-medium">
              <span className="w-1.5 h-1.5 rounded-full bg-danger" />
              <span>Needs descriptions to enable queries</span>
            </div>
          )}
        </div>

        {isLoadingDetail && !selectedDetail ? (
          <div className="bg-paper border border-line rounded-2xl p-8 h-80 animate-pulse flex items-center justify-center text-moss-soft text-xs font-sans">
            Loading database schema metadata...
          </div>
        ) : selectedDetail ? (
          <SchemaExplorer
            datasourceDetail={selectedDetail}
            isAdmin={isAdmin}
            onGlossaryUpdated={handleGlossaryUpdated}
          />
        ) : (
          <div className="bg-paper border border-line rounded-2xl p-8 text-center text-moss-soft text-xs font-sans">
            No schema details available. Please select a datasource.
          </div>
        )}
      </section>

      {/* 4. Admin Only Add Datasource Modal */}
      {isAdmin && (
        <AddDataSourceModal
          isOpen={isAddModalOpen}
          onClose={() => setIsAddModalOpen(false)}
          onSuccess={handleNewDataSourceCreated}
        />
      )}
    </div>
  );
};

export default Sources;
