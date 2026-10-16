/**
 * Server-Sent Events (SSE) reader for streaming QueryMind agent runs.
 *
 * Consumes the streaming response from POST /chat/query using fetch and
 * ReadableStream, yielding typed AgentEvent objects with abort support.
 */

export type AgentEventType =
  | 'step'
  | 'clarify'
  | 'sql'
  | 'rows'
  | 'chart'
  | 'explanation'
  | 'error'
  | 'done'
  | 'heartbeat';

export interface AgentEvent<T = any> {
  type: AgentEventType;
  payload: T;
  ts: string;
}

export interface StreamQueryOptions {
  conversationId?: string;
  signal?: AbortSignal;
  token?: string | null;
}

/**
 * Async generator that posts a natural language query and streams AgentEvents in real-time.
 *
 * @param question - The user question to evaluate.
 * @param options - Optional conversation ID, abort signal, and in-memory auth token.
 */
export async function* streamChatQuery(
  question: string,
  options: StreamQueryOptions = {}
): AsyncGenerator<AgentEvent, void, unknown> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    Accept: 'text/event-stream',
  };

  if (options.token) {
    headers.Authorization = `Bearer ${options.token}`;
  }

  const response = await fetch('/chat/query', {
    method: 'POST',
    headers,
    body: JSON.stringify({
      question,
      conversation_id: options.conversationId,
    }),
    signal: options.signal,
  });

  if (!response.ok) {
    let errorDetail = response.statusText;
    try {
      const json = await response.json();
      errorDetail = json.detail?.message || json.message || errorDetail;
    } catch {
      // Use statusText fallback
    }
    throw new Error(`SSE stream initiation failed (${response.status}): ${errorDetail}`);
  }

  if (!response.body) {
    throw new Error('Response body is null or does not support ReadableStream.');
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n\n');
      buffer = lines.pop() || '';

      for (const block of lines) {
        const trimmed = block.trim();
        if (!trimmed) continue;

        // Extract "data: " lines from block
        const dataLines = trimmed
          .split('\n')
          .filter((line) => line.startsWith('data: '))
          .map((line) => line.slice(6).trim());

        for (const dataStr of dataLines) {
          try {
            const eventObj: AgentEvent = JSON.parse(dataStr);
            yield eventObj;
          } catch (err) {
            console.warn('Failed to parse SSE event payload:', dataStr, err);
          }
        }
      }
    }

    // Flush any remaining data in buffer
    if (buffer.trim()) {
      const remainingLines = buffer
        .split('\n')
        .filter((line) => line.startsWith('data: '))
        .map((line) => line.slice(6).trim());

      for (const dataStr of remainingLines) {
        try {
          const eventObj: AgentEvent = JSON.parse(dataStr);
          yield eventObj;
        } catch {
          // ignore incomplete trailing buffer
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}
