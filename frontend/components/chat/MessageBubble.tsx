"use client";

import ReactMarkdown from "react-markdown";

import SyntaxHighlighter from "react-syntax-highlighter";

import { atomDark } from "react-syntax-highlighter/dist/esm/styles/prism";

import {
  Volume2,
} from "lucide-react";

type Props = {
  message: string;

  isUser?: boolean;

  citationPage?: number;

  citationText?: string;

  onCitationClick?: (
    page: number
  ) => void;

  streaming?: boolean;
};

export default function MessageBubble({
  message,
  isUser,
  citationPage,
  citationText,
  onCitationClick,
  streaming,
}: Props) {
  const speak = () => {
    const utterance =
      new SpeechSynthesisUtterance(
        message
      );

    utterance.lang =
      "en-US";

    utterance.rate =
      1;

    speechSynthesis.speak(
      utterance
    );
  };

  return (
    <div
      className={`mb-6 flex ${
        isUser
          ? "justify-end"
          : "justify-start"
      }`}
    >
      <div
        className={`max-w-[80%] rounded-2xl px-5 py-4 shadow ${
          isUser
            ? "bg-indigo-500 text-white"
            : "bg-white text-black"
        }`}
      >
        <div className="mb-3 flex items-center justify-between">
          <div className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            {isUser
              ? "You"
              : "AI"}
          </div>

          {!isUser && (
            <button
              onClick={speak}
              className="rounded-lg p-2 transition hover:bg-slate-100"
            >
              <Volume2
                size={18}
              />
            </button>
          )}
        </div>

        <div className="prose prose-sm max-w-none">
          <ReactMarkdown
            components={{
              code(props) {
                const {
                  children,
                  className,
                } = props;

                const match =
                  /language-(\w+)/.exec(
                    className || ""
                  );

                return match ? (
                  <SyntaxHighlighter
                    style={atomDark}
                    language={match[1]}
                    PreTag="div"
                  >
                    {String(
                      children
                    ).replace(
                      /\n$/,
                      ""
                    )}
                  </SyntaxHighlighter>
                ) : (
                  <code className="rounded bg-slate-200 px-1 py-0.5">
                    {children}
                  </code>
                );
              },
              a(props) {
                const { href, children } = props;
                if (href?.startsWith("#source-")) {
                  // For now, when they click the source, we just invoke onCitationClick with page 1
                  // In a fuller implementation, we'd extract the exact page from the sources list.
                  return (
                    <button
                      onClick={(e) => {
                        e.preventDefault();
                        onCitationClick?.(1); 
                      }}
                      className="inline-flex items-center justify-center px-1.5 py-0.5 ml-1 text-xs font-semibold text-indigo-700 bg-indigo-100 rounded hover:bg-indigo-200 transition-colors"
                      title="Click to view source document"
                    >
                      {children}
                    </button>
                  );
                }
                return <a {...props} className="text-indigo-500 hover:underline" />;
              }
            }}
          >
            {message.replace(/\[Nguồn (\d+)\]/g, "[Nguồn $1](#source-$1)")}
          </ReactMarkdown>

          {streaming && (
            <span className="ml-1 animate-pulse">
              ▋
            </span>
          )}
        </div>

        {/* Disabled hardcoded citation rendering */}
        {/*!isUser &&
          citationPage && (
            <button
              onClick={() =>
                onCitationClick?.(
                  citationPage
                )
              }
              className="mt-3 rounded-lg bg-slate-200 px-3 py-2 text-left text-xs text-slate-700 hover:bg-slate-300"
            >
              <div>
                Source: Page{" "}
                {
                  citationPage
                }
              </div>

              {citationText && (
                <div className="mt-2 max-w-[300px] rounded bg-slate-100 p-2 text-left text-xs text-slate-600">
                  "
                  {
                    citationText
                  }
                  "
                </div>
              )}
            </button>
          )*/}
      </div>
    </div>
  );
}