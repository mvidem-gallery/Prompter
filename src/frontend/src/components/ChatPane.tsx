import React, { useState } from "react";
import { ArrowDown, Check, Copy, RefreshCw, Sparkles, Trash2 } from "lucide-react";
import { useSmartAutoScroll } from "../hooks/useSmartAutoScroll";
import type { ChatMessage } from "../types/api";
import { MarkdownRenderer } from "./MarkdownRenderer";

interface ChatPaneProps {
  scale: number;
  messages: ChatMessage[];
  generating: boolean;
  onRegenerate: () => void;
  onClearChat: () => void;
}

export const ChatPane: React.FC<ChatPaneProps> = ({
  scale,
  messages,
  generating,
  onRegenerate,
  onClearChat,
}) => {
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const {
    containerRef,
    bottomRef,
    showJumpToLatest,
    handleScroll,
    scrollToBottom,
  } = useSmartAutoScroll([messages, generating], messages.length > 0);

  const handleCopyMessage = async (id: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      window.setTimeout(() => setCopiedId((prev) => (prev === id ? null : prev)), 1600);
    } catch {
      // Ignore clipboard failures
    }
  };

  return (
    <section
      style={{ fontSize: `${14.5 * scale}px` }}
      className="flex h-full min-w-0 flex-col rounded-2xl border border-gemini-border/70 bg-gemini-surface"
    >
      <div className="flex items-center justify-between border-b border-gemini-border/60 px-4 py-2.5">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-gemini-accent" />
          <span className="text-[0.95em] font-semibold text-gemini-text">
            Чат та AI-підказки
          </span>
        </div>
        {messages.length > 0 && (
          <button
            type="button"
            onClick={onClearChat}
            className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[0.78em] text-gemini-muted transition hover:bg-gemini-hover hover:text-gemini-text"
            title="Очистити історію чату"
          >
            <Trash2 className="h-3.5 w-3.5" />
            <span>Очистити чат</span>
          </button>
        )}
      </div>

      <div className="relative min-h-0 flex-1">
        <div
          ref={containerRef}
          onScroll={handleScroll}
          className="h-full space-y-5 overflow-y-auto px-4 py-4"
        >
        {messages.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center gap-3 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-gemini-accent/20 to-gemini-purple/20 text-gemini-accent">
              <Sparkles className="h-6 w-6" />
            </div>
            <div className="max-w-md space-y-1">
              <h2 className="text-[1.1em] font-semibold text-gemini-text">
                Чим можу допомогти?
              </h2>
              <p className="text-[0.88em] text-gemini-muted">
                Поставте запитання, надішліть код чи формули LaTeX, або запустіть запис
                для автоматичних підказок у реальному часі.
              </p>
            </div>
          </div>
        ) : (
          messages.map((msg, index) => {
            const isUser = msg.role === "user";
            const isLastAssistant =
              !isUser &&
              index === messages.length - 1;

            if (isUser) {
              return (
                <div key={msg.message_id || index} className="flex justify-end">
                  <div className="max-w-[82%] rounded-2xl rounded-br-sm bg-gemini-userBubble px-4 py-2.5 text-gemini-text shadow-sm">
                    <p className="whitespace-pre-wrap text-[0.95em] leading-relaxed">
                      {msg.text}
                    </p>
                  </div>
                </div>
              );
            }

            return (
              <div
                key={msg.message_id || index}
                className="flex items-start gap-3"
              >
                <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-gemini-accent/30 to-gemini-purple/30 text-gemini-accent">
                  <Sparkles className="h-3.5 w-3.5" />
                </div>

                <div className="min-w-0 flex-1 space-y-2">
                  <div className="flex flex-wrap items-center gap-2 text-[0.76em] text-gemini-muted">
                    <span className="font-medium text-gemini-text">
                      {msg.model_name || "Gemini"}
                    </span>
                    {msg.ttft_seconds > 0 && (
                      <span>• TTFT {msg.ttft_seconds.toFixed(2)}с</span>
                    )}
                    {msg.elapsed_seconds > 0 && (
                      <span>• {msg.elapsed_seconds.toFixed(2)}с</span>
                    )}
                    {msg.live && (
                      <span className="inline-flex items-center gap-1 rounded bg-gemini-accent/20 px-1.5 py-0.5 text-gemini-accent">
                        <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-gemini-accent" />
                        Live
                      </span>
                    )}
                    {msg.cancelled && (
                      <span className="rounded bg-gemini-warn/20 px-1.5 py-0.5 text-gemini-warn">
                        Зупинено
                      </span>
                    )}
                  </div>

                  <div className="text-[0.95em] text-gemini-text">
                    {msg.text ? (
                      <MarkdownRenderer
                        content={msg.text}
                        streaming={Boolean(msg.live) || (isLastAssistant && generating)}
                      />
                    ) : (
                      <span className="inline-flex items-center gap-1.5 text-gemini-muted">
                        <span className="h-2 w-2 animate-ping rounded-full bg-gemini-accent" />
                        Генерую відповідь...
                      </span>
                    )}
                  </div>

                  {msg.text && (
                    <div className="flex items-center gap-1 pt-0.5">
                      <button
                        type="button"
                        onClick={() => handleCopyMessage(msg.message_id || String(index), msg.text)}
                        className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[0.76em] text-gemini-muted transition hover:bg-gemini-hover hover:text-gemini-text"
                        title="Копіювати відповідь"
                      >
                        {copiedId === (msg.message_id || String(index)) ? (
                          <>
                            <Check className="h-3.5 w-3.5 text-gemini-success" />
                            <span className="text-gemini-success">Скопійовано</span>
                          </>
                        ) : (
                          <>
                            <Copy className="h-3.5 w-3.5" />
                            <span>Копіювати</span>
                          </>
                        )}
                      </button>

                      {isLastAssistant && !generating && !msg.live && (
                        <button
                          type="button"
                          onClick={onRegenerate}
                          className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[0.76em] text-gemini-muted transition hover:bg-gemini-hover hover:text-gemini-text"
                          title="Згенерувати ще раз"
                        >
                          <RefreshCw className="h-3.5 w-3.5" />
                          <span>Повторити</span>
                        </button>
                      )}
                    </div>
                  )}
                </div>
              </div>
            );
          })
        )}
          <div ref={bottomRef} />
        </div>

        {showJumpToLatest && (
          <button
            type="button"
            onClick={scrollToBottom}
            className="absolute bottom-3 right-4 inline-flex items-center gap-1.5 rounded-full border border-gemini-border bg-gemini-elevated/95 px-3 py-1.5 text-[0.78em] font-medium text-gemini-text shadow-lg backdrop-blur transition hover:border-gemini-accent/60 hover:bg-gemini-hover"
            title="Прокрутити до останнього"
          >
            <ArrowDown className="h-3.5 w-3.5 text-gemini-accent" />
            <span>До останнього</span>
          </button>
        )}
      </div>
    </section>
  );
};
