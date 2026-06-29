import { X } from "lucide-react";
import { useThemeStore } from "@/stores/themeStore";

interface ConfirmModalProps {
  isOpen: boolean;
  title: string;
  message: string;
  confirmText?: string;
  cancelText?: string;
  onConfirm: () => void;
  onCancel: () => void;
  isDestructive?: boolean;
}

export default function ConfirmModal({
  isOpen,
  title,
  message,
  confirmText = "Confirm",
  cancelText = "Cancel",
  onConfirm,
  onCancel,
  isDestructive = true,
}: ConfirmModalProps) {
  const { darkMode } = useThemeStore();

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/50 p-4 animate-in fade-in duration-200">
      <div 
        className={`w-full max-w-sm rounded-2xl shadow-xl animate-in zoom-in-95 duration-200 overflow-hidden ${
          darkMode ? "bg-slate-900 border border-slate-800" : "bg-white"
        }`}
      >
        <div className={`flex items-center justify-between p-4 border-b ${darkMode ? "border-slate-800" : "border-slate-100"}`}>
          <h3 className={`text-lg font-bold ${darkMode ? "text-slate-100" : "text-slate-800"}`}>
            {title}
          </h3>
          <button 
            onClick={onCancel}
            className={`p-1 rounded-md transition-colors ${
              darkMode ? "text-slate-400 hover:bg-slate-800 hover:text-slate-200" : "text-slate-500 hover:bg-slate-100 hover:text-slate-700"
            }`}
          >
            <X size={20} />
          </button>
        </div>
        
        <div className="p-5">
          <p className={`text-sm ${darkMode ? "text-slate-300" : "text-slate-600"}`}>
            {message}
          </p>
        </div>
        
        <div className={`flex items-center justify-end gap-3 p-4 bg-opacity-50 ${darkMode ? "bg-slate-950/50" : "bg-slate-50"}`}>
          <button
            onClick={onCancel}
            className={`px-4 py-2 text-sm font-medium rounded-lg transition-colors ${
              darkMode 
                ? "text-slate-300 hover:bg-slate-800" 
                : "text-slate-700 hover:bg-slate-200 bg-slate-100"
            }`}
          >
            {cancelText}
          </button>
          <button
            onClick={() => {
              onConfirm();
              onCancel();
            }}
            className={`px-4 py-2 text-sm font-medium text-white rounded-lg transition-colors ${
              isDestructive 
                ? "bg-red-500 hover:bg-red-600 shadow-sm shadow-red-500/20" 
                : "bg-indigo-600 hover:bg-indigo-700 shadow-sm shadow-indigo-600/20"
            }`}
          >
            {confirmText}
          </button>
        </div>
      </div>
    </div>
  );
}
