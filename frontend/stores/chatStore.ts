import { create } from "zustand";
import { persist } from "zustand/middleware";
import { chatApi } from "@/lib/api";
import { fetchDocuments } from "@/services/document";
import { Chat, Message } from "@/types/chat";

type ChatStore = {
  chats: Chat[];
  currentChatId: string | null;
  currentSessionId: number | null;
  loading: boolean;
  selectedFile?: string;
  currentPdfPage: number;
  highlightText: string;

  setLoading: (value: boolean) => void;
  setSelectedFile: (file?: string) => void;
  setCurrentPdfPage: (page: number) => void;
  setCurrentChatId: (id: string | null) => void;
  setHighlightText: (text: string) => void;
  addMessage: (message: Message) => void;

  createNewChat: () => void;
  loadSessions: () => Promise<void>;
  loadMessages: (sessionId: number) => Promise<void>;
  loadMoreMessages: (sessionId: number, skip: number) => Promise<void>;
  saveMessage: (role: string, content: string) => Promise<void>;
  deleteChat: (id: string) => void;
  renameChat: (id: string, title: string) => void;

  uploadedFiles: PDFDocument[];
  addUploadedFile: (file: PDFDocument) => void;
  toggleFileGeneration: (id: string) => void;
  removeFile: (id: string) => void;
  loadUploadedFiles: () => Promise<void>;
};
 
export type PDFDocument = {
  id: string;
  name: string;
  fileUrl: string; // Nên là URL từ MinIO
  useForGeneration: boolean;
  status?: string;
};

export const useChatStore = create<ChatStore>()(
  persist(
    (set, get) => ({
      chats: [],
      currentChatId: null,
      currentSessionId: null,
      loading: false,
      selectedFile: undefined,
      currentPdfPage: 1,
      highlightText: "",
      uploadedFiles: [],

      setLoading: (value) => set({ loading: value }),
      setSelectedFile: (file) => set({ selectedFile: file }),
      setCurrentPdfPage: (page) => set({ currentPdfPage: page }),
      setCurrentChatId: (id) => set({ currentChatId: id }),
      setHighlightText: (text) => set({ highlightText: text }),

      addMessage: (message) => {
        const { chats, currentChatId } = get();
        
        const updatedChats = chats.map((chat) =>
          chat.id === currentChatId
            ? {
                ...chat,
                title: chat.messages.length === 0 ? message.text.slice(0, 30) : chat.title,
                messages: [...chat.messages, message],
              }
            : chat
        );
        
        set({ chats: updatedChats });
      },

      createNewChat: async () => {
        const session = await chatApi.createSession("New Chat");
        const newChat = {
          id: session.id, // Use ID from backend instead of random UUID
          title: "New Chat",
          messages: [],
        };
        
        set((state) => ({
          chats: [newChat, ...state.chats],
          currentChatId: newChat.id,
        }));
      },

      renameChat: async (id, title) => {
        await chatApi.renameSession(Number(id), title);
        const chats = get().chats.map((chat) =>
          chat.id === id ? { ...chat, title } : chat
        );
        
        set({ chats });
      },

      deleteChat: async (id) => {
        await chatApi.deleteSession(Number(id));
        const chats = get().chats.filter((chat) => chat.id !== id);

        if (chats.length === 0) {
          set({
            chats: [],
            currentChatId: null,
            currentSessionId: null,
          });
          return;
        }

        set({
          chats,
          currentChatId: null,
          currentSessionId: null,
        });
      },
      
       loadSessions: async () => {
        const sessions = await chatApi.getSessions();
        if (!sessions || sessions.length === 0) {
          set({
            chats: [],
            currentChatId: null,
            currentSessionId: null,
          });
          return;
        }
        const chats: Chat[] = sessions.map((s: any) => ({
          id: String(s.id),
          title: s.title,
          messages: [],
        }));

        set({
          chats,
          currentChatId: null,
          currentSessionId: null,
        });
      },

      loadMessages: async (sessionId: number) => {
        const messages = await chatApi.getMessages(sessionId, 0);
        if (!messages) return;
        const { chats } = get();
        set({
          chats: chats.map(chat =>
            chat.id === String(sessionId)
              ? {
                  ...chat,
                  messages: messages.map((m: any) => ({
                    text: m.content,
                    isUser: m.role === "user",
                  })),
                  hasMore: messages.length === 20,
                }
              : chat
          ),
          currentChatId: String(sessionId),
          currentSessionId: sessionId,
        });
      },

      loadMoreMessages: async (sessionId: number, skip: number) => {
        const olderMessages = await chatApi.getMessages(sessionId, skip);
        if (!olderMessages || olderMessages.length === 0) {
          const { chats } = get();
          set({
            chats: chats.map(chat =>
              chat.id === String(sessionId) ? { ...chat, hasMore: false } : chat
            )
          });
          return;
        }

        const { chats } = get();
        set({
          chats: chats.map(chat =>
            chat.id === String(sessionId)
              ? {
                  ...chat,
                  messages: [
                    ...olderMessages.map((m: any) => ({
                      text: m.content,
                      isUser: m.role === "user",
                    })),
                    ...chat.messages
                  ],
                  hasMore: olderMessages.length === 20,
                }
              : chat
          )
        });
      },

      saveMessage: async (role: string, content: string) => {
        const { currentSessionId } = get();
        if (!currentSessionId) return;
        await chatApi.saveMessage(currentSessionId, role, content);
      },

      addUploadedFile: (file) => set((state) => ({ 
        uploadedFiles: [...state.uploadedFiles, file] 
      })),

      toggleFileGeneration: (id) => set((state) => ({
        uploadedFiles: state.uploadedFiles.map(doc => 
          doc.id === id ? { ...doc, useForGeneration: !doc.useForGeneration } : doc
        )
      })),
      
      removeFile: (id) => set((state) => ({
        uploadedFiles: state.uploadedFiles.filter(doc => doc.id !== id)
      })),

      loadUploadedFiles: async () => {
        try {
          const docs = await fetchDocuments();
          const { uploadedFiles } = get();
          
          const newUploadedFiles = docs.map(doc => {
            const existing = uploadedFiles.find(f => String(f.id) === String(doc.id));
            return {
              id: String(doc.id),
              name: doc.name,
              fileUrl: doc.url,
              useForGeneration: existing ? existing.useForGeneration : false,
              status: doc.status,
            };
          });
          
          set({ uploadedFiles: newUploadedFiles });
        } catch (error) {
          console.error("Failed to load uploaded files:", error);
        }
      },
    }),
    {
      name: "rag-chat-storage",
    }
  )
);