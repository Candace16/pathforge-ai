import { useState, useRef, useEffect } from 'react';
import { chatWithAssistant } from '../api/assistant';
import { useLearner } from '../contexts/LearnerContext';
import { GlassButton } from '../components/ui';
import type { ChatMessage } from '../types';
import { Send, Sparkles, RotateCcw } from 'lucide-react';

const SUGGESTIONS = [
  'Why am I learning Statistics first?',
  'What should I do next?',
  'Why was this resource recommended?',
  'What if I study 12 hours a week?',
  'What is my current progress?',
  'Why did my roadmap change?',
];

export default function AIGuide() {
  const { learnerId } = useLearner();
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 'welcome',
      role: 'assistant',
      content: "Hi! I'm your PathForge tutor. Ask me to explain any concept, review your progress, or plan your next steps — I know your skills, gaps, and learning path, and I'll teach with examples and exercises.",
      timestamp: new Date(),
    },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  const handleSend = async (text?: string) => {
    const msg = text || input.trim();
    if (!msg || loading) return;

    const userMsg: ChatMessage = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: msg,
      timestamp: new Date(),
    };

    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    setLoading(true);
    setError(null);

    try {
      const response = await chatWithAssistant(msg, learnerId, conversationId);

      const assistantMsg: ChatMessage = {
        id: `assistant-${Date.now()}`,
        role: 'assistant',
        content: response.message,
        toolCalls: response.tool_calls_used,
        timestamp: new Date(),
      };

      setMessages((prev) => [...prev, assistantMsg]);

      if (response.conversation_id) {
        setConversationId(response.conversation_id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to get response');
      const errorMsg: ChatMessage = {
        id: `error-${Date.now()}`,
        role: 'assistant',
        content: 'Sorry, I encountered an error. Please try again.',
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setLoading(false);
      inputRef.current?.focus();
    }
  };

  const handleRetry = () => {
    const lastUserMsg = [...messages].reverse().find((m) => m.role === 'user');
    if (lastUserMsg) {
      setMessages((prev) => prev.slice(0, -1)); // Remove error message
      handleSend(lastUserMsg.content);
    }
  };

  return (
    <div className="max-w-3xl mx-auto flex flex-col h-full min-h-80">
      {/* Header */}
      <div className="mb-4 animate-fade-rise flex-shrink-0">
        <div className="flex items-center gap-3">
          <div className="neu-circle w-11 h-11 flex items-center justify-center" style={{ borderRadius: '14px' }}>
            <Sparkles size={18} style={{ color: 'var(--accent)' }} />
          </div>
          <div>
            <h1 className="text-2xl" style={{ fontFamily: 'var(--font-display)' }}>PathForge Guide</h1>
            <p className="text-xs text-muted">Your AI learning advisor</p>
          </div>
        </div>
      </div>

      {/* Messages */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto space-y-4 pr-2 pb-4">
        {messages.map((msg) => (
          <div
            key={msg.id}
            className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'} animate-fade-rise`}
          >
            <div
              className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm ${
                msg.role === 'user' ? '' : ''
              }`}
              style={
                msg.role === 'user'
                  ? {
                      background: 'var(--accent-soft)',
                      boxShadow: 'var(--shadow-in-sm)',
                      borderBottomRightRadius: '6px',
                    }
                  : {
                      background: 'var(--surface)',
                      boxShadow: 'var(--shadow-out-sm)',
                      borderBottomLeftRadius: '6px',
                    }
              }
            >
              <div className="whitespace-pre-wrap leading-relaxed">{msg.content}</div>

              {/* Tool calls used */}
              {msg.toolCalls && msg.toolCalls.length > 0 && (
                <div className="mt-2 pt-2 border-t" style={{ borderColor: 'var(--border-light)' }}>
                  <p className="text-xs text-muted">
                    🔧 Used: {msg.toolCalls.join(', ')}
                  </p>
                </div>
              )}
            </div>
          </div>
        ))}

        {/* Typing indicator */}
        {loading && (
          <div className="flex justify-start animate-fade-in">
            <div className="rounded-2xl px-4 py-3" style={{ background: 'var(--surface)', boxShadow: 'var(--shadow-out-sm)' }}>
              <div className="flex gap-1.5">
                {[0, 1, 2].map((i) => (
                  <div
                    key={i}
                    className="w-2 h-2 rounded-full"
                    style={{
                      background: 'var(--accent)',
                      animation: `typing-dot 1.4s infinite ${i * 0.2}s`,
                    }}
                  />
                ))}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Suggestions (only if few messages) */}
      {messages.length <= 2 && (
        <div className="chat-prompts flex sm:flex-wrap gap-2 py-3 flex-shrink-0">
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              onClick={() => handleSend(s)}
              className="neu-btn px-4 py-2 rounded-full text-xs"
              style={{ color: 'var(--muted-foreground)' }}
            >
              {s}
            </button>
          ))}
        </div>
      )}

      {/* Error retry */}
      {error && (
        <div className="flex justify-center py-2 flex-shrink-0">
          <GlassButton size="sm" onClick={handleRetry}>
            <RotateCcw size={12} className="inline mr-1" /> Retry
          </GlassButton>
        </div>
      )}

      {/* Input */}
      <div className="flex-shrink-0 pt-4">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="flex gap-2"
        >
          <div className="flex-1 min-w-0 relative">
            <input
              ref={inputRef}
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask your tutor anything..."
              className="w-full neu-pill px-6 py-3.5 text-sm"
              disabled={loading}
              aria-label="Message input"
            />
          </div>
          <button
            type="submit"
            disabled={!input.trim() || loading}
            className="neu-btn w-12 h-12 rounded-[14px] flex items-center justify-center disabled:opacity-30"
            style={{ color: 'var(--accent-strong)' }}
            aria-label="Send message"
          >
            <Send size={16} style={{ color: 'var(--accent-strong)' }} />
          </button>
        </form>
      </div>
    </div>
  );
}
