import React, { useState, useRef, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useAuth } from '../../lib/auth';
import { streamChatQuery, streamClarify } from '../../lib/sse';
import { apiGet } from '../../lib/api';
import {
  type ChatMessage,
  type ChatStep,
  AnswerCard,
  ClarifyCard,
  ErrorCard,
  Composer,
  type ComposerHandle,
  StepsDrawer,
  EmptyStateView,
} from '../../components/chat';

interface DataSourceOption {
  id: string | number;
  name: string;
  is_demo?: boolean;
}

/**
 * Chat Workspace Page:
 * - Centre column (max 820px) with message list.
 * - Right drawer (360px, closable) for 'Agent steps' and 'SQL'.
 * - Empty state with serif headline and 4 lilac chips loaded from active datasource.
 * - Composer paper card fixed at bottom, 24px radius, auto-growing, ink send button, shortcuts.
 * - Live streaming via sse.ts with stepper pills, clarify cards, answer cards, error cards, and stop button.
 */
export const Chat: React.FC = () => {
  const { token } = useAuth();
  const [conversationId, setConversationId] = useState<string | undefined>(undefined);
  const [conversationTitle, setConversationTitle] = useState<string>('');
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputQuestion, setInputQuestion] = useState<string>('');
  const [isStreaming, setIsStreaming] = useState<boolean>(false);
  const [activeDatasourceName, setActiveDatasourceName] = useState<string>('Charminar Mart Demo');
  const [suggestedQuestions, setSuggestedQuestions] = useState<string[]>([
    'Top 5 best-selling product categories by revenue this quarter',
    'Monthly order volume trend across store vs web channels',
    'Which branch has the highest return rate and why?',
    'Average customer order value grouped by tier',
  ]);

  // Drawer state
  const [isDrawerOpen, setIsDrawerOpen] = useState<boolean>(false);
  const [drawerMessageId, setDrawerMessageId] = useState<string | null>(null);

  // References
  const composerRef = useRef<ComposerHandle>(null);
  const abortControllerRef = useRef<AbortController | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const [searchParams] = useSearchParams();

  // Load existing conversation or auto-run question from URL search params
  useEffect(() => {
    const urlConvId = searchParams.get('conversation_id');
    const urlQuestion = searchParams.get('q');

    if (urlConvId && urlConvId !== conversationId) {
      setConversationId(urlConvId);
      apiGet<any>(`/history/${urlConvId}`)
        .then((detail) => {
          if (detail && detail.title) {
            setConversationTitle(detail.title);
            if (detail.messages && detail.messages.length > 0) {
              const loadedMsgs: ChatMessage[] = detail.messages.map((m: any) => ({
                id: `msg_${m.id}`,
                role: m.role as 'user' | 'assistant',
                content: m.content || '',
                sql: m.sql,
                rows: m.result_summary
                  ? {
                      columns: m.result_summary.columns || [],
                      rows: m.result_summary.sample_rows || [],
                      row_count: m.result_summary.total_row_count || 0,
                    }
                  : undefined,
                chart: m.chart_spec,
                explanation: m.content,
                steps: [],
                createdAt: m.created_at,
              }));
              setMessages(loadedMsgs);
            }
          }
        })
        .catch(() => {});
    } else if (urlQuestion && messages.length === 0 && !isStreaming) {
      handleSendQuestion(urlQuestion);
    }
  }, [searchParams]);

  // Fetch active datasource from /datasources on mount
  useEffect(() => {
    let isMounted = true;
    async function loadDatasource() {
      try {
        const list = await apiGet<DataSourceOption[]>('/datasources');
        if (isMounted && Array.isArray(list) && list.length > 0) {
          const active = list.find((d) => d.is_demo) || list[0];
          setActiveDatasourceName(active.name);
          if (active.name.toLowerCase().includes('charminar') || active.is_demo) {
            setSuggestedQuestions([
              'Top 5 best-selling product categories by revenue this quarter',
              'Monthly order volume trend across store vs web channels',
              'Which branch has the highest return rate and why?',
              'Average customer order value grouped by tier',
            ]);
          } else {
            setSuggestedQuestions([
              'Show summary row count across primary analytical tables',
              'Distribution of customer activity by month',
              'Top performing items by sales transaction volume',
              'Recent status breakdown of unprocessed orders',
            ]);
          }
        }
      } catch {
        // Fallback to default demo questions
      }
    }
    loadDatasource();
    return () => {
      isMounted = false;
    };
  }, []);

  // Auto-scroll to bottom when messages update
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Handle Stopping an active streaming run
  const handleStop = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    setIsStreaming(false);
    setMessages((prev) =>
      prev.map((m) => (m.isStreaming ? { ...m, isStreaming: false } : m))
    );
  };

  // Helper to send a question
  const handleSendQuestion = async (questionToSend?: string) => {
    const q = (questionToSend || inputQuestion).trim();
    if (!q || isStreaming) return;

    // Reset input
    setInputQuestion('');

    // Ensure conversation title is first question
    if (!conversationTitle) {
      setConversationTitle(q);
    }

    // Generate client conversation ID if first question
    let activeConvId = conversationId;
    if (!activeConvId) {
      activeConvId = `conv_${Date.now()}_${Math.random().toString(36).substring(2, 9)}`;
      setConversationId(activeConvId);
    }

    const userMessageId = `msg_${Date.now()}_user`;
    const assistantMessageId = `msg_${Date.now() + 1}_assistant`;

    const userMsg: ChatMessage = {
      id: userMessageId,
      role: 'user',
      content: q,
      steps: [],
      createdAt: new Date().toISOString(),
    };

    const assistantMsg: ChatMessage = {
      id: assistantMessageId,
      role: 'assistant',
      content: '',
      steps: [],
      isStreaming: true,
      createdAt: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    setIsStreaming(true);

    // Abort controller for Stop button
    const controller = new AbortController();
    abortControllerRef.current = controller;

    try {
      const stream = streamChatQuery(q, {
        conversationId: activeConvId,
        signal: controller.signal,
        token,
      });

      for await (const event of stream) {
        setMessages((prev) =>
          prev.map((msg) => {
            if (msg.id !== assistantMessageId) return msg;

            const updated = { ...msg };

            switch (event.type) {
              case 'step': {
                const stepData = event.payload || {};
                const stepObj: ChatStep = {
                  id: `step_${updated.steps.length}_${Date.now()}`,
                  step: stepData.step || 'ROUTE',
                  message: stepData.message || '',
                  timestamp: event.ts,
                  sub_id: stepData.sub_id,
                };
                updated.steps = [...updated.steps, stepObj];
                updated.activeStep = stepData.step;
                break;
              }
              case 'clarify': {
                updated.clarify = {
                  run_id: event.payload.run_id,
                  question: event.payload.question,
                  options: event.payload.options || [],
                };
                break;
              }
              case 'sql': {
                updated.sql = event.payload.sql || '';
                break;
              }
              case 'rows': {
                updated.rows = {
                  columns: event.payload.columns || [],
                  rows: event.payload.rows || [],
                  row_count: event.payload.row_count ?? (event.payload.rows?.length || 0),
                };
                break;
              }
              case 'chart': {
                updated.chart = event.payload;
                break;
              }
              case 'explanation': {
                updated.explanation = event.payload.explanation || '';
                break;
              }
              case 'error': {
                updated.error = {
                  code: event.payload.code || 'AGENT_ERROR',
                  message: event.payload.message || 'Execution failed',
                  hint: event.payload.hint || 'Please try rephrasing the question.',
                };
                break;
              }
              case 'done': {
                updated.isStreaming = false;
                break;
              }
            }

            return updated;
          })
        );
      }
    } catch (err: any) {
      if (err.name === 'AbortError') {
        // User clicked Stop
      } else {
        const errorData = err.data || {};
        setMessages((prev) =>
          prev.map((msg) => {
            if (msg.id !== assistantMessageId) return msg;
            return {
              ...msg,
              isStreaming: false,
              error: {
                code: errorData.code || 'STREAM_ERROR',
                message: errorData.message || err.message || 'Failed to complete query stream',
                hint: errorData.hint || 'Please check your connection and try rephrasing.',
              },
            };
          })
        );
      }
    } finally {
      setIsStreaming(false);
      abortControllerRef.current = null;
      setMessages((prev) =>
        prev.map((m) => (m.id === assistantMessageId ? { ...m, isStreaming: false } : m))
      );
    }
  };

  // Handle Clarification Option Selection
  const handleSelectClarification = async (
    assistantMsgId: string,
    runId: string,
    chosenOption: string
  ) => {
    if (isStreaming) return;

    // Append user's clarification selection into UI
    const clarifyUserMsg: ChatMessage = {
      id: `msg_${Date.now()}_clarify_user`,
      role: 'user',
      content: `Chosen option: ${chosenOption}`,
      steps: [],
      createdAt: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, clarifyUserMsg]);
    setIsStreaming(true);

    const controller = new AbortController();
    abortControllerRef.current = controller;

    try {
      const stream = streamClarify(runId, chosenOption, {
        signal: controller.signal,
        token,
      });

      for await (const event of stream) {
        setMessages((prev) =>
          prev.map((msg) => {
            if (msg.id !== assistantMsgId) return msg;

            const updated = { ...msg, isStreaming: true };

            switch (event.type) {
              case 'step': {
                const stepData = event.payload || {};
                const stepObj: ChatStep = {
                  id: `step_${updated.steps.length}_${Date.now()}`,
                  step: stepData.step || 'EXECUTE',
                  message: stepData.message || '',
                  timestamp: event.ts,
                };
                updated.steps = [...updated.steps, stepObj];
                updated.activeStep = stepData.step;
                break;
              }
              case 'sql': {
                updated.sql = event.payload.sql || '';
                break;
              }
              case 'rows': {
                updated.rows = {
                  columns: event.payload.columns || [],
                  rows: event.payload.rows || [],
                  row_count: event.payload.row_count ?? (event.payload.rows?.length || 0),
                };
                break;
              }
              case 'chart': {
                updated.chart = event.payload;
                break;
              }
              case 'explanation': {
                updated.explanation = event.payload.explanation || '';
                break;
              }
              case 'error': {
                updated.error = {
                  code: event.payload.code || 'AGENT_ERROR',
                  message: event.payload.message || 'Execution error during clarification',
                  hint: event.payload.hint || 'Please try rephrasing.',
                };
                break;
              }
              case 'done': {
                updated.isStreaming = false;
                break;
              }
            }

            return updated;
          })
        );
      }
    } catch (err: any) {
      if (err.name !== 'AbortError') {
        const errorData = err.data || {};
        setMessages((prev) =>
          prev.map((msg) => {
            if (msg.id !== assistantMsgId) return msg;
            return {
              ...msg,
              isStreaming: false,
              error: {
                code: errorData.code || 'CLARIFY_FAILED',
                message: errorData.message || err.message || 'Clarification stream failed',
                hint: errorData.hint || 'Please submit a new question.',
              },
            };
          })
        );
      }
    } finally {
      setIsStreaming(false);
      abortControllerRef.current = null;
      setMessages((prev) =>
        prev.map((m) => (m.id === assistantMsgId ? { ...m, isStreaming: false } : m))
      );
    }
  };

  // Focus and pre-fill composer for "Try rephrasing"
  const handleTryRephrase = (previousQuestion?: string) => {
    if (composerRef.current) {
      if (previousQuestion) {
        composerRef.current.setValueAndFocus(previousQuestion);
      } else {
        composerRef.current.focus();
      }
    }
  };

  // Drawer Message selection
  const latestAssistantMessage = [...messages].reverse().find((m) => m.role === 'assistant');
  const targetDrawerMessage = drawerMessageId
    ? messages.find((m) => m.id === drawerMessageId)
    : latestAssistantMessage;

  return (
    <div className="relative min-h-[calc(100vh-4rem)] flex flex-col justify-between">
      {/* Conversation Header / Title */}
      {conversationTitle && (
        <div className="sticky top-16 z-10 bg-oat/90 backdrop-blur-xs border-b border-line px-4 py-2 text-center">
          <p className="text-xs font-sans text-moss-soft truncate max-w-[600px] mx-auto">
            Conversation:{' '}
            <span className="font-medium text-moss-ink italic">"{conversationTitle}"</span>
          </p>
        </div>
      )}

      {/* Main Centre Column (max 820px) */}
      <div className="w-full max-w-[820px] mx-auto px-4 pt-6 pb-44 flex-1">
        {messages.length === 0 ? (
          /* Empty State View */
          <EmptyStateView
            datasourceName={activeDatasourceName}
            suggestedQuestions={suggestedQuestions}
            onSelectQuestion={(q) => handleSendQuestion(q)}
          />
        ) : (
          /* Message List */
          <div className="space-y-6">
            {messages.map((message, index) => {
              if (message.role === 'user') {
                return (
                  <div
                    key={message.id}
                    className="flex justify-end"
                  >
                    <div className="max-w-[85%] bg-oat border border-line rounded-2xl rounded-tr-xs px-5 py-3.5 shadow-xs text-moss-ink text-sm sm:text-base font-sans font-medium">
                      {message.content}
                    </div>
                  </div>
                );
              }

              // Assistant message
              const previousUserMsg = messages[index - 1]?.content;

              return (
                <div key={message.id} className="space-y-4">
                  {/* Clarify Card (if clarification requested) */}
                  {message.clarify && (
                    <ClarifyCard
                      clarify={message.clarify}
                      disabled={isStreaming}
                      onSelectOption={(opt) =>
                        handleSelectClarification(message.id, message.clarify!.run_id, opt)
                      }
                    />
                  )}

                  {/* Error Card (if error occurred) */}
                  {message.error && (
                    <ErrorCard
                      error={message.error}
                      onTryRephrase={() => handleTryRephrase(previousUserMsg)}
                    />
                  )}

                  {/* Answer Result Card */}
                  {(!message.error || message.sql || message.rows) && (
                    <AnswerCard
                      message={message}
                      onOpenDrawer={() => {
                        setDrawerMessageId(message.id);
                        setIsDrawerOpen(true);
                      }}
                    />
                  )}
                </div>
              );
            })}
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* Right Drawer (360px, closable) for Agent steps and SQL */}
      <StepsDrawer
        isOpen={isDrawerOpen}
        onClose={() => setIsDrawerOpen(false)}
        steps={targetDrawerMessage?.steps || []}
        activeStep={targetDrawerMessage?.activeStep}
        sql={targetDrawerMessage?.sql}
        explanation={targetDrawerMessage?.explanation}
        isStreaming={targetDrawerMessage?.isStreaming}
      />

      {/* Composer (paper card fixed at bottom, 24px radius, ink send button, shortcuts) */}
      <Composer
        ref={composerRef}
        value={inputQuestion}
        onChange={setInputQuestion}
        onSend={() => handleSendQuestion()}
        onStop={handleStop}
        isStreaming={isStreaming}
      />
    </div>
  );
};

export default Chat;
