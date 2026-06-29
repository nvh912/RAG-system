"use client";

import {
  useEffect,
  useRef,
  useState,
} from "react";

import {
  Send,
  Mic,
} from "lucide-react";

type Props = {
  onSend: (
    text: string
  ) => void;

  loading?: boolean;
};

declare global {
  interface Window {
    SpeechRecognition: any;

    webkitSpeechRecognition: any;
  }
}

export default function ChatInput({
  onSend,
  loading,
}: Props) {
  const [text, setText] =
    useState("");

  const [
    listening,
    setListening,
  ] = useState(false);

  const recognitionRef =
    useRef<any>(null);

  useEffect(() => {
    const SpeechRecognition =
      window
        .SpeechRecognition ||
      window
        .webkitSpeechRecognition;

    if (!SpeechRecognition)
      return;

    const recognition =
      new SpeechRecognition();

    recognition.lang =
      "en-US";

    recognition.continuous =
      false;

    recognition.interimResults =
      true;

    recognition.onstart =
      () => {
        setListening(true);
      };

    recognition.onend =
      () => {
        setListening(false);
      };

    recognition.onresult =
      (event: any) => {
        let transcript =
          "";

        for (
          let i = 0;
          i <
          event.results.length;
          i++
        ) {
          transcript +=
            event.results[i][0]
              .transcript;
        }

        setText(
          transcript
        );
      };

    recognitionRef.current =
      recognition;
  }, []);

  const handleSend = () => {
    if (
      !text.trim() ||
      loading
    )
      return;

    onSend(text);

    setText("");
  };

  const startListening =
    () => {
      if (loading)
        return;

      recognitionRef.current?.start();
    };

  return (
    <div className="border-t border-slate-200 bg-white p-4">
      <div className="flex items-end gap-3 text-slate-500">
        <textarea
          value={text}
          disabled={loading}
          onChange={(e) =>
            setText(
              e.target.value
            )
          }
          placeholder={
            loading
              ? "AI is thinking..."
              : "Ask something..."
          }
          rows={1}
          className="flex-1 resize-none rounded-2xl border border-slate-300 px-4 py-3 outline-none transition focus:border-indigo-500 disabled:bg-slate-100"
          onKeyDown={(e) => {
            if (
              e.key ===
                "Enter" &&
              !e.shiftKey
            ) {
              e.preventDefault();

              handleSend();
            }
          }}
        />

        <button
          onClick={
            startListening
          }
          disabled={loading}
          className={`rounded-2xl p-3 transition ${
            listening
              ? "bg-red-500 text-white"
              : "bg-slate-200 hover:bg-slate-300"
          } disabled:cursor-not-allowed disabled:opacity-50`}
        >
          <Mic size={20} />
        </button>

        <button
          onClick={
            handleSend
          }
          disabled={loading}
          className="rounded-2xl bg-indigo-500 p-3 text-white transition hover:bg-indigo-600 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Send size={20} />
        </button>
      </div>

      {listening && (
        <div className="mt-2 text-sm text-red-500">
          Listening...
        </div>
      )}
    </div>
  );
}