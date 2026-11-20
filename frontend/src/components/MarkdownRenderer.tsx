import React, { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import rehypeHighlight from "rehype-highlight";
import { Check, Copy } from "lucide-react";
import "katex/dist/katex.min.css";
import "highlight.js/styles/github-dark.css";

/**
 * Convert \[...\] and \(...\) LaTeX delimiters to $$...$$ and $...$ outside code blocks
 * so remark-math + rehype-katex render all standard LLM math outputs seamlessly.
 */
function normalizeMathDelimiters(markdown: string): string {
  const codeBlockRegex = /(```[\s\S]*?```|`[^`\n]+`)/g;
  const parts = markdown.split(codeBlockRegex);
  return parts
    .map((part, index) => {
      if (index % 2 === 1) return part; // leave code untouched
      return part
        .replace(/\\\[([\s\S]*?)\\\]/g, (_m, inner: string) => `\n$$\n${inner.trim()}\n$$\n`)
        .replace(/\\\(([\s\S]*?)\\\)/g, (_m, inner: string) => `$${inner.trim()}$`);
    })
    .join("");
}

function extractTextContent(node: React.ReactNode): string {
  if (typeof node === "string" || typeof node === "number") {
    return String(node);
  }
  if (Array.isArray(node)) {
    return node.map(extractTextContent).join("");
  }
  if (React.isValidElement(node) && node.props) {
    return extractTextContent((node.props as { children?: React.ReactNode }).children);
  }
  return "";
}

interface CodeBlockProps {
  className?: string;
  children?: React.ReactNode;
}

function CodeBlock({ className, children }: CodeBlockProps) {
  const [copied, setCopied] = useState(false);
  const langMatch = /language-([\w-]+)/.exec(className || "");
  const language = langMatch ? langMatch[1] : "code";
  const rawCode = extractTextContent(children).replace(/\n$/, "");

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(rawCode);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      // Clipboard API may be unavailable in restricted contexts
    }
  };

  return (
    <div className="my-2.5 overflow-hidden rounded-xl border border-gemini-border/70 bg-gemini-code">
      <div className="flex items-center justify-between border-b border-gemini-border/60 bg-gemini-surface/80 px-3 py-1.5 text-xs text-gemini-muted">
        <span className="font-mono uppercase tracking-wider">{language}</span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-gemini-muted transition hover:bg-gemini-hover hover:text-gemini-text"
          title="Копіювати код"
        >
          {copied ? (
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
      </div>
      <pre className="overflow-x-auto p-3 text-[0.875em] leading-relaxed">
        <code className={className}>{children}</code>
      </pre>
    </div>
  );
}

const STREAM_THROTTLE_MS = 100;

interface MarkdownRendererProps {
  content: string;
  className?: string;
  streaming?: boolean;
}

export const MarkdownRenderer: React.FC<MarkdownRendererProps> = React.memo(
  ({ content, className = "", streaming = false }) => {
    const [throttledContent, setThrottledContent] = useState(content);
    const lastRenderAtRef = useRef<number>(0);

    useEffect(() => {
      if (!streaming) {
        setThrottledContent(content);
        lastRenderAtRef.current = Date.now();
        return;
      }

      const now = Date.now();
      const elapsed = now - lastRenderAtRef.current;
      if (elapsed >= STREAM_THROTTLE_MS) {
        lastRenderAtRef.current = now;
        setThrottledContent(content);
        return;
      }

      const timer = window.setTimeout(() => {
        lastRenderAtRef.current = Date.now();
        setThrottledContent(content);
      }, STREAM_THROTTLE_MS - elapsed);

      return () => window.clearTimeout(timer);
    }, [content, streaming]);

    const activeContent = streaming ? throttledContent : content;
    const normalized = normalizeMathDelimiters(activeContent);

    return (
      <div className={`prompter-markdown break-words leading-relaxed ${className}`}>
        <ReactMarkdown
          remarkPlugins={[remarkMath]}
          rehypePlugins={[rehypeKatex, rehypeHighlight]}
          components={{
            pre({ children }) {
              const child = React.Children.only(children) as React.ReactElement<{
                className?: string;
                children?: React.ReactNode;
              }>;
              return (
                <CodeBlock className={child?.props?.className}>
                  {child?.props?.children}
                </CodeBlock>
              );
            },
            code({ className: codeClassName, children, ...rest }) {
              return (
                <code
                  className={`rounded bg-gemini-elevated px-1.5 py-0.5 font-mono text-[0.88em] text-gemini-accent ${codeClassName ?? ""}`}
                  {...rest}
                >
                  {children}
                </code>
              );
            },
            a({ href, children, ...rest }) {
              return (
                <a
                  href={href}
                  target="_blank"
                  rel="noreferrer"
                  className="text-gemini-accent underline decoration-gemini-accent/40 hover:text-gemini-accentHover"
                  {...rest}
                >
                  {children}
                </a>
              );
            },
          }}
        >
          {normalized}
        </ReactMarkdown>
      </div>
    );
  }
);

MarkdownRenderer.displayName = "MarkdownRenderer";
