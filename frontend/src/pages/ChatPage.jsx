import { useCallback, useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Bot,
  MessageSquarePlus,
  Send,
  SlidersHorizontal,
  Sparkles,
  User,
} from 'lucide-react';
import CitationCard from '../components/CitationCard';
import { useToast } from '../context/ToastContext';
import { getApiErrorMessage } from '../services/api';
import { chatService } from '../services/chatService';
import { formatRelativeTime } from '../utils/formatters';

export default function ChatPage() {
  const { showToast } = useToast();
  const [searchParams, setSearchParams] = useSearchParams();
  const initialSessionId = searchParams.get('session')
    ? Number(searchParams.get('session'))
    : null;

  const [sessions, setSessions] = useState([]);
  const [activeSessionId, setActiveSessionId] = useState(initialSessionId);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [error, setError] = useState('');

  // Retrieval options
  const [showFilters, setShowFilters] = useState(false);
  const [useHybrid, setUseHybrid] = useState(true);
  const [fileType, setFileType] = useState('');
  const [topK, setTopK] = useState(5);

  const endRef = useRef(null);

  const loadSessions = useCallback(async () => {
    try {
      const data = await chatService.getSessions();
      setSessions(data.sessions || []);
    } catch {
      // Non-fatal sidebar load
    }
  }, []);

  const loadHistory = useCallback(async (sessionId) => {
    if (!sessionId) {
      setMessages([]);
      return;
    }
    setLoadingHistory(true);
    setError('');
    try {
      const data = await chatService.getHistory(sessionId);
      setMessages(data.messages || []);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Could not load conversation history.'));
      setMessages([]);
    } finally {
      setLoadingHistory(false);
    }
  }, []);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  useEffect(() => {
    if (activeSessionId) {
      loadHistory(activeSessionId);
    }
  }, [activeSessionId, loadHistory]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  const startNewChat = () => {
    setActiveSessionId(null);
    setMessages([]);
    setError('');
    setSearchParams({});
  };

  const selectSession = (id) => {
    setActiveSessionId(id);
    setSearchParams({ session: String(id) });
  };

  const handleSend = async (e) => {
    e?.preventDefault();
    const question = input.trim();
    if (!question || sending) return;

    setInput('');
    setError('');
    const tempUserMsg = {
      id: `temp-${Date.now()}`,
      role: 'user',
      content: question,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, tempUserMsg]);
    setSending(true);

    try {
      const res = await chatService.sendMessage({
        question,
        sessionId: activeSessionId,
        topK,
        useHybrid,
        fileType: fileType || undefined,
      });

      if (!activeSessionId) {
        setActiveSessionId(res.session_id);
        setSearchParams({ session: String(res.session_id) });
      }

      const assistantMsg = {
        id: `ai-${Date.now()}`,
        role: 'assistant',
        content: res.answer,
        sources: res.sources || [],
        latency_ms: res.latency_ms,
        token_usage: res.token_usage,
        no_answer: res.no_answer,
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, assistantMsg]);
      await loadSessions();
    } catch (err) {
      const msg = getApiErrorMessage(err, 'Failed to generate answer.');
      setError(msg);
      showToast(msg, 'error');
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-[260px_1fr] gap-5 h-[calc(100vh-8.5rem)] min-h-[540px]">
      {/* Sessions sidebar */}
      <aside className="hidden lg:flex flex-col rounded-2xl border border-slate-200/80 bg-white shadow-card overflow-hidden">
        <div className="p-3.5 border-b border-slate-100">
          <button
            type="button"
            onClick={startNewChat}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-brand-600 px-3.5 py-2.5 text-sm font-medium text-white shadow-sm hover:bg-brand-700 transition"
          >
            <MessageSquarePlus className="h-4 w-4" />
            New Chat
          </button>
        </div>
        <div className="flex-1 overflow-y-auto scrollbar-thin p-2 space-y-1">
          {sessions.length === 0 ? (
            <p className="px-3 py-6 text-center text-xs text-slate-400">
              Your conversations will appear here.
            </p>
          ) : (
            sessions.map((sess) => (
              <button
                key={sess.id}
                type="button"
                onClick={() => selectSession(sess.id)}
                className={`w-full text-left rounded-xl px-3 py-2.5 transition ${
                  activeSessionId === sess.id
                    ? 'bg-brand-50 text-brand-700 ring-1 ring-brand-100'
                    : 'text-slate-700 hover:bg-slate-50'
                }`}
              >
                <p className="truncate text-xs font-medium">{sess.title}</p>
                <p className="mt-0.5 text-[10px] text-slate-400">
                  {sess.message_count} msgs • {formatRelativeTime(sess.updated_at)}
                </p>
              </button>
            ))
          )}
        </div>
      </aside>

      {/* Main chat panel */}
      <section className="flex flex-col rounded-2xl border border-slate-200/80 bg-white shadow-card overflow-hidden">
        {/* Top bar */}
        <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
              <Sparkles className="h-4 w-4" />
            </div>
            <div>
              <p className="text-sm font-semibold text-slate-900">Knowledge Assistant</p>
              <p className="text-[11px] text-slate-400">
                Grounded answers with inline document citations
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={startNewChat}
              className="lg:hidden inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-600"
            >
              <MessageSquarePlus className="h-3.5 w-3.5" />
              New
            </button>
            <button
              type="button"
              onClick={() => setShowFilters((p) => !p)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                showFilters
                  ? 'border-brand-200 bg-brand-50 text-brand-700'
                  : 'border-slate-200 text-slate-600 hover:bg-slate-50'
              }`}
            >
              <SlidersHorizontal className="h-3.5 w-3.5" />
              Retrieval
            </button>
          </div>
        </div>

        {showFilters && (
          <div className="flex flex-wrap items-center gap-4 border-b border-slate-100 bg-slate-50/70 px-4 py-2.5 text-xs">
            <label className="flex items-center gap-2 cursor-pointer text-slate-700">
              <input
                type="checkbox"
                checked={useHybrid}
                onChange={(e) => setUseHybrid(e.target.checked)}
                className="rounded border-slate-300 text-brand-600 focus:ring-brand-500"
              />
              Hybrid search (Vector + Keyword)
            </label>
            <label className="flex items-center gap-2 text-slate-700">
              File type:
              <select
                value={fileType}
                onChange={(e) => setFileType(e.target.value)}
                className="rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs"
              >
                <option value="">All</option>
                <option value="pdf">PDF</option>
                <option value="docx">DOCX</option>
                <option value="txt">TXT</option>
              </select>
            </label>
            <label className="flex items-center gap-2 text-slate-700">
              Top-K:
              <input
                type="number"
                min={1}
                max={10}
                value={topK}
                onChange={(e) => setTopK(Math.max(1, Math.min(10, Number(e.target.value) || 5)))}
                className="w-14 rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs"
              />
            </label>
          </div>
        )}

        {/* Messages */}
        <div className="flex-1 overflow-y-auto scrollbar-thin p-4 sm:p-6 space-y-5">
          {loadingHistory ? (
            <div className="flex h-full items-center justify-center">
              <div className="h-7 w-7 animate-spin rounded-full border-2 border-brand-200 border-t-brand-600" />
            </div>
          ) : messages.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center text-center px-4">
              <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-50 text-brand-600 mb-4">
                <Bot className="h-7 w-7" />
              </div>
              <h3 className="text-base font-semibold text-slate-900">
                Ask anything about your documents
              </h3>
              <p className="mt-1 max-w-md text-sm text-slate-500">
                I retrieve the most relevant passages from your indexed PDFs, DOCX, and TXT files and generate cited answers via Groq.
              </p>
              <div className="mt-6 grid grid-cols-1 sm:grid-cols-2 gap-2.5 w-full max-w-lg">
                {[
                  'Summarize the key policies in my uploaded documents.',
                  'What are the main deadlines or action items mentioned?',
                ].map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    onClick={() => setInput(prompt)}
                    className="rounded-xl border border-slate-200 bg-slate-50/70 px-3.5 py-2.5 text-left text-xs font-medium text-slate-700 hover:border-brand-300 hover:bg-brand-50/40 transition"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex gap-3 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                {msg.role !== 'user' && (
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-brand-600 text-white mt-0.5">
                    <Bot className="h-4 w-4" />
                  </div>
                )}

                <div
                  className={`max-w-[85%] sm:max-w-[78%] space-y-2.5 ${
                    msg.role === 'user' ? 'items-end' : 'items-start'
                  }`}
                >
                  <div
                    className={`rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap ${
                      msg.role === 'user'
                        ? 'bg-brand-600 text-white rounded-tr-sm'
                        : 'bg-slate-50 text-slate-800 border border-slate-200/80 rounded-tl-sm'
                    }`}
                  >
                    {msg.content}
                  </div>

                  {msg.role === 'assistant' && msg.sources && msg.sources.length > 0 && (
                    <div className="space-y-1.5">
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                        Sources ({msg.sources.length})
                        {msg.latency_ms ? ` • ${Math.round(msg.latency_ms)} ms` : ''}
                      </p>
                      <div className="space-y-1.5">
                        {msg.sources.map((src, idx) => (
                          <CitationCard key={`${src.chunk_id}-${idx}`} source={src} index={idx} />
                        ))}
                      </div>
                    </div>
                  )}
                </div>

                {msg.role === 'user' && (
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-slate-200 text-slate-700 mt-0.5">
                    <User className="h-4 w-4" />
                  </div>
                )}
              </div>
            ))
          )}

          {sending && (
            <div className="flex gap-3">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-brand-600 text-white">
                <Bot className="h-4 w-4" />
              </div>
              <div className="rounded-2xl rounded-tl-sm border border-slate-200 bg-slate-50 px-4 py-3">
                <div className="flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-brand-500 animate-bounce" />
                  <span className="h-2 w-2 rounded-full bg-brand-500 animate-bounce [animation-delay:150ms]" />
                  <span className="h-2 w-2 rounded-full bg-brand-500 animate-bounce [animation-delay:300ms]" />
                  <span className="ml-2 text-xs text-slate-500">Searching documents & thinking...</span>
                </div>
              </div>
            </div>
          )}

          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-700">
              {error}
            </div>
          )}
          <div ref={endRef} />
        </div>

        {/* Input bar */}
        <form
          onSubmit={handleSend}
          className="border-t border-slate-100 bg-white p-3 sm:p-4"
        >
          <div className="flex items-end gap-2.5">
            <textarea
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  handleSend();
                }
              }}
              placeholder="Ask a question about your uploaded documents..."
              className="flex-1 resize-none rounded-xl border border-slate-200 bg-slate-50/50 px-4 py-2.5 text-sm text-slate-900 outline-none transition focus:border-brand-500 focus:bg-white focus:ring-2 focus:ring-brand-100 max-h-32"
            />
            <button
              type="submit"
              disabled={!input.trim() || sending}
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-600 text-white shadow-sm transition hover:bg-brand-700 disabled:opacity-50"
              aria-label="Send question"
            >
              <Send className="h-4 w-4" />
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
