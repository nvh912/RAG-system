"use client";

import {
  useEffect,
  useRef,
  useState,
} from "react";

import { useRouter } from "next/navigation";

import Sidebar from "@/components/sidebar/Sidebar";
import ChatInput from "@/components/chat/ChatInput";
import MessageBubble from "@/components/chat/MessageBubble";
import FileUpload from "@/components/chat/FileUpload";
import PDFViewer from "@/components/pdf/PDFViewer";
import PDFManager from "@/components/pdf/PDFManager";
import { streamAIResponse } from "@/services/chat";
import { Message } from "@/types/chat";
import { useChatStore } from "@/stores/chatStore";
import { useThemeStore } from "@/stores/themeStore";
import { useAuthStore } from "@/stores/authStore";

export default function ChatPage() {
  const router = useRouter();

  const {
    token,
    hydrated,
    loadAuth,
    user,
  } = useAuthStore();

  useEffect(() => {
    loadAuth();
  }, []);

  useEffect(() => {
    if (
      hydrated &&
      !token
    ) {
      router.push("/login");
    }
  }, [
    hydrated,
    token,
    router,
  ]);

  useEffect(() => {
    if (hydrated && token) {
      loadSessions();
      loadUploadedFiles();
    }
  }, [hydrated, token]);

  const {
    chats,
    currentChatId,
    currentSessionId,
    loading,
    selectedFile,
    currentPdfPage,
    highlightText,
    uploadedFiles,

    setLoading,
    setSelectedFile,
    setCurrentPdfPage,
    setCurrentChatId,
    setHighlightText,

    loadSessions,
    loadUploadedFiles,
    loadMessages,
    loadMoreMessages,
    saveMessage,
    createNewChat,
    deleteChat,
    renameChat,
    addMessage,
  } = useChatStore();

  const { darkMode } =
    useThemeStore();

  const bottomRef =
    useRef<HTMLDivElement>(null);
  
  const [loadingMore, setLoadingMore] = useState(false);

  const currentChat = chats.find(
    (chat) =>
      chat.id ===
      currentChatId
  );

  useEffect(() => {
    bottomRef.current?.scrollIntoView(
      {
        behavior:
          currentChat?.messages
            .length === 1
            ? "auto"
            : "smooth",
      }
    );
  }, [currentChat?.messages]);

  const handleSendMessage =
    async (text: string) => {
      if (!text.trim() || !currentChatId)
        return;

      const userMessage: Message =
        {
          text,

          isUser: true,
        };

      addMessage(userMessage);
      await saveMessage("user", text);

      const documentIds = uploadedFiles
        .filter(f => f.useForGeneration)
        .map(f => Number(f.id));

      try {
        setLoading(true);
        let aiText = "";

        await streamAIResponse(
          currentChatId,
          text,
          documentIds,
          (chunk: string) => {
            aiText += chunk;

            useChatStore.setState((state) => {
              const chat = state.chats.find((c) => c.id === currentChatId);
              if (!chat) return state;

              const newMessages = [...chat.messages];
              
              if (newMessages.length > 0 && newMessages[newMessages.length - 1].isUser) {
                  // First chunk: add the AI message
                  newMessages.push({ text: aiText, isUser: false });
              } else {
                  // Subsequent chunks: update the last AI message
                  newMessages[newMessages.length - 1] = {
                    ...newMessages[newMessages.length - 1],
                    text: aiText,
                  };
              }

              return {
                chats: state.chats.map((c) =>
                  c.id === currentChatId ? { ...c, messages: newMessages } : c
                ),
              };
            });
          }
        );
        
        /*
        const utterance = new SpeechSynthesisUtterance(aiText);
        utterance.lang = "en-US";
        speechSynthesis.speak(utterance);
        */

        setLoading(false);

        await saveMessage("assistant", aiText)
      } catch (error) {
        console.error(
          error
        );

        addMessage({
          text: "AI failed to respond.",

          isUser: false,
        });

        setLoading(false);
      }
    };

  if (!hydrated) {
    return (
      <div className="flex h-screen items-center justify-center">
        Loading...
      </div>
    );
  }

  if (!token)
    return null;

  return (
    <div
      className={`flex h-screen overflow-hidden ${
        darkMode
          ? "bg-slate-950"
          : "bg-[#F8FAFC]"
      }`}
    >
      <Sidebar
        chats={chats}
        currentChatId={
          currentChatId
        }
        onSelectChat={(id) => {
          setCurrentChatId(id)
          loadMessages(Number(id))
        }}
        onNewChat={
          createNewChat
        }
        onDeleteChat={
          deleteChat
        }
        onRenameChat={
          renameChat
        }
        username={user?.username}
        email={user?.email}  
      />

      <div
        className={`flex flex-1 flex-col border-r relative ${
          darkMode
            ? "border-slate-800 bg-slate-900"
            : "bg-white"
        }`}
      >
        {!currentChatId ? (
          <div className="flex flex-1 flex-col items-center justify-center p-8 text-center animate-in fade-in zoom-in duration-500">
            <div className="mb-6 flex h-24 w-24 items-center justify-center rounded-3xl bg-indigo-500/10 text-indigo-500">
              <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path></svg>
            </div>
            <h1 className="text-4xl font-bold text-slate-700 dark:text-slate-200 mb-4">
              Welcome to RAG Assistant
            </h1>
            <p className="text-slate-500 mb-8 max-w-md">
              Start a new conversation or select an existing one from the sidebar. You can also upload PDF documents to get context-aware answers.
            </p>
            <div className="flex gap-4">
              <button 
                onClick={createNewChat}
                className="rounded-xl bg-indigo-500 px-6 py-3 font-medium text-white shadow-lg transition hover:bg-indigo-600 hover:-translate-y-1"
              >
                + Create New Chat
              </button>
            </div>
          </div>
        ) : (
          <>
            <div 
              className="flex-1 overflow-y-auto px-4 py-6 md:px-10 md:py-8 scroll-smooth"
              onScroll={async (e) => {
                const target = e.target as HTMLDivElement;
                if (target.scrollTop === 0 && currentChat?.hasMore && !loadingMore && currentSessionId) {
                  setLoadingMore(true);
                  const oldScrollHeight = target.scrollHeight;
                  
                  await loadMoreMessages(currentSessionId, currentChat.messages.length);
                  
                  setTimeout(() => {
                    target.scrollTop = target.scrollHeight - oldScrollHeight;
                    setLoadingMore(false);
                  }, 50);
                }
              }}
            >
              {loadingMore && (
                <div className="text-center text-xs text-slate-400 py-2 animate-pulse">
                  Loading older messages...
                </div>
              )}

              {currentChat?.messages.map((message, index) => (
                <MessageBubble
                  key={index}
                  message={message.text}
                  isUser={message.isUser}
                  citationPage={message.citationPage}
                  citationText={message.citationText}
                  onCitationClick={(page) => {
                    setCurrentPdfPage(page);
                    setHighlightText(message.citationText || "");
                  }}
                  streaming={
                    loading &&
                    index === currentChat.messages.length - 1 &&
                    !message.isUser
                  }
                />
              ))}

              {loading && currentChat?.messages.length && currentChat.messages[currentChat.messages.length - 1].isUser ? (
                <div className="mt-4 flex gap-1 items-center px-4 py-3 w-fit rounded-2xl bg-slate-100 dark:bg-slate-800 animate-in fade-in slide-in-from-bottom-2">
                  <div className="w-2 h-2 rounded-full bg-indigo-400 animate-bounce" style={{ animationDelay: '0ms' }} />
                  <div className="w-2 h-2 rounded-full bg-indigo-400 animate-bounce" style={{ animationDelay: '150ms' }} />
                  <div className="w-2 h-2 rounded-full bg-indigo-400 animate-bounce" style={{ animationDelay: '300ms' }} />
                </div>
              ) : null}

              <div ref={bottomRef} />
            </div>

            <ChatInput onSend={handleSendMessage} />
          </>
        )}
      </div>

      <div
        className={`hidden w-[380px] min-w-[320px] max-w-[450px] md:flex flex-col shrink-0 ${
          darkMode
            ? "bg-slate-950"
            : "bg-slate-100"
        }`}
      >
        {selectedFile ? (
          <div className="flex h-full flex-col relative">
            <button 
              onClick={() => setSelectedFile(undefined)} 
              className={`absolute left-4 top-4 z-[60] rounded px-3 py-1 text-sm font-medium shadow ${
                darkMode ? "bg-slate-800 text-slate-200 hover:bg-slate-700" : "bg-white text-slate-700 hover:bg-slate-100"
              }`}
            >
              ⬅ Back to list
            </button>
            <div className="flex-1 overflow-hidden pt-12">
              <PDFViewer
                file={selectedFile}
                currentPage={currentPdfPage}
                highlightText={highlightText}
              />
            </div>
          </div>
        ) : (
          <PDFManager />
        )}
      </div>
    </div>
  );
}