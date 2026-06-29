"use client";

import {
  MessageSquarePlus,
  Trash2,
  Pencil,
  Check,
  Menu,
  X,
  LogOut, 
  ChevronUp,
} from "lucide-react";

import {
  useMemo,
  useState,
} from "react";
import { useRouter } from "next/navigation";
import { Chat } from "@/types/chat";
import { useAuthStore } from "@/stores/authStore";
import ConfirmModal from "@/components/ui/ConfirmModal";

type Props = {
  chats: Chat[];

  currentChatId: string | null;

  onSelectChat: (
    id: string
  ) => void;

  onNewChat: () => void;

  onDeleteChat: (
    id: string
  ) => void;

  onRenameChat: (
    id: string,
    title: string
  ) => void;

  username?: string;
  email?: string;
};

export default function Sidebar({
  chats,
  currentChatId,
  onSelectChat,
  onNewChat,
  onDeleteChat,
  onRenameChat,
  username = "", email = "",
}: Props) {
  const [search, setSearch] =
    useState("");

  const [open, setOpen] =
    useState(false);

  const [
    editingId,
    setEditingId,
  ] = useState<
    string | null
  >(null);

  const [
    editingTitle,
    setEditingTitle,
  ] = useState("");

  const [chatToDelete, setChatToDelete] = useState<string | null>(null);

  const filteredChats =
    useMemo(() => {
      return chats.filter(
        (chat) =>
          chat.title
            .toLowerCase()
            .includes(
              search.toLowerCase()
            )
      );
    }, [search, chats]);

  const [menuOpen, setMenuOpen] = useState(false);
  const router = useRouter();
  const { logout } = useAuthStore()

  const initials = (username || "")
    .split(" ")
    .map(w => w[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  async function handleLogout() {
    await logout()
    router.push("/login")
  }

  return (
    <>
      <button
        onClick={() =>
          setOpen(true)
        }
        className="fixed left-4 top-4 z-50 rounded-xl bg-slate-900 p-3 text-white shadow-lg md:hidden"
      >
        <Menu size={22} />
      </button>

      {open && (
        <div
          onClick={() =>
            setOpen(false)
          }
          className="fixed inset-0 z-40 bg-black/40 md:hidden"
        />
      )}

      <div
        className={`fixed left-0 top-0 z-50 flex h-screen w-[280px] flex-col border-r border-slate-800 bg-slate-900 text-white transition-transform md:relative md:translate-x-0 ${
          open
            ? "translate-x-0"
            : "-translate-x-full"
        }`}
      >
        <div className="flex items-center justify-between border-b border-slate-800 p-4">
          <button
            onClick={onNewChat}
            className="flex flex-1 items-center justify-center gap-2 rounded-xl bg-indigo-500 px-4 py-3 font-medium transition hover:bg-indigo-600"
          >
            <MessageSquarePlus
              size={18}
            />

            New Chat
          </button>

          <button
            onClick={() =>
              setOpen(false)
            }
            className="ml-2 rounded-lg p-2 hover:bg-slate-800 md:hidden"
          >
            <X size={20} />
          </button>
        </div>

        <div className="border-b border-slate-800 p-4">
          <input
            placeholder="Search chats..."
            value={search}
            onChange={(e) =>
              setSearch(
                e.target.value
              )
            }
            className="w-full rounded-xl border border-slate-700 bg-slate-800 px-4 py-3 outline-none focus:border-indigo-500"
          />
        </div>

        <div className="flex-1 overflow-y-auto p-3">
          {filteredChats.map(
            (chat) => (
              <div
                key={chat.id}
                className={`mb-2 rounded-xl px-3 py-3 transition border ${
                  currentChatId === chat.id
                    ? "bg-indigo-500/20 text-indigo-200 border-indigo-500/30 shadow-sm"
                    : "border-transparent hover:bg-slate-800 text-slate-300 hover:text-slate-100"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  {editingId ===
                  chat.id ? (
                    <input
                      value={
                        editingTitle
                      }
                      onChange={(
                        e
                      ) =>
                        setEditingTitle(
                          e.target
                            .value
                        )
                      }
                      className="w-full rounded bg-slate-800 px-2 py-1 text-sm outline-none"
                    />
                  ) : (
                    <button
                      onClick={() => {
                        onSelectChat(
                          chat.id
                        );

                        setOpen(
                          false
                        );
                      }}
                      className="flex-1 text-left text-sm"
                    >
                      {
                        chat.title
                      }
                    </button>
                  )}

                  <div className="flex items-center gap-2">
                    {editingId ===
                    chat.id ? (
                      <button
                        onClick={() => {
                          onRenameChat(
                            chat.id,
                            editingTitle
                          );

                          setEditingId(
                            null
                          );
                        }}
                      >
                        <Check
                          size={
                            16
                          }
                        />
                      </button>
                    ) : (
                      <button
                        title="Rename chat"
                        onClick={() => {
                          setEditingId(
                            chat.id
                          );

                          setEditingTitle(
                            chat.title
                          );
                        }}
                        className="text-slate-400 hover:text-indigo-400 transition"
                      >
                        <Pencil
                          size={
                            16
                          }
                        />
                      </button>
                    )}

                    <button
                      title="Delete chat"
                      onClick={() => setChatToDelete(chat.id)}
                      className="text-slate-400 hover:text-red-400 transition"
                    >
                      <Trash2
                        size={16}
                      />
                    </button>
                  </div>
                </div>
              </div>
            )
          )}
        </div>

      {/* User menu dropdown */}
      {menuOpen && (
        <div className="absolute bottom-[68px] left-2 right-2 overflow-hidden rounded-xl border border-slate-700 bg-slate-800">
          {/* Header */}
          <div className="flex items-center gap-3 border-b border-slate-700 px-4 py-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-full bg-indigo-500 text-sm font-medium">
              {initials}
            </div>
            <div>
              <p className="text-sm font-medium">{username}</p>
              <p className="text-xs text-slate-400">{email}</p>
            </div>
          </div>

          {/* Logout */}
          <button
            onClick={handleLogout}
            className="flex w-full items-center gap-3 px-4 py-3 text-sm text-red-400 transition hover:bg-red-400/10"
          >
            <LogOut size={16} />
            Log out
          </button>
        </div>
      )}

      {/* User button */}
      <div className="border-t border-slate-800 p-2">
        <button
          onClick={() => setMenuOpen(prev => !prev)}
          className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 transition hover:bg-slate-800"
        >
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-indigo-500 text-xs font-medium">
            {initials}
          </div>
          <div className="flex-1 text-left">
            <p className="text-sm font-medium">{username}</p>
            <p className="text-xs text-slate-400">Free</p>
          </div>
          <ChevronUp
            size={16}
            className={`text-slate-400 transition-transform ${menuOpen ? "" : "rotate-180"}`}
          />
        </button>
      </div>
    </div>
      <ConfirmModal
        isOpen={chatToDelete !== null}
        title="Delete Chat"
        message="Are you sure you want to delete this chat? This action cannot be undone."
        confirmText="Delete"
        onConfirm={() => {
          if (chatToDelete) {
            onDeleteChat(chatToDelete);
          }
        }}
        onCancel={() => setChatToDelete(null)}
      />
    </>
  );
}