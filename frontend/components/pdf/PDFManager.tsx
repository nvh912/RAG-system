import { useState, useEffect, DragEvent } from "react";
import { useChatStore } from "@/stores/chatStore";
import { uploadPDF } from "@/services/upload";
import { deleteDocument } from "@/services/document";
import toast from "react-hot-toast";
import { Upload, Trash2, Loader2 } from "lucide-react";
import { useThemeStore } from "@/stores/themeStore";
import ConfirmModal from "@/components/ui/ConfirmModal";

export default function PDFManager() {
  const { uploadedFiles, addUploadedFile, toggleFileGeneration, setSelectedFile, removeFile, loadUploadedFiles } = useChatStore();
  const [uploading, setUploading] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [docToDelete, setDocToDelete] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [processingFiles, setProcessingFiles] = useState<{id: string, name: string}[]>([]);
  const { darkMode } = useThemeStore();

  // Poll for document status updates
  useEffect(() => {
    const hasProcessingFiles = uploadedFiles.some(f => f.status === "uploaded" || f.status === "ingesting");
    if (!hasProcessingFiles) return;

    const interval = setInterval(() => {
      loadUploadedFiles();
    }, 2000);

    return () => clearInterval(interval);
  }, [uploadedFiles, loadUploadedFiles]);

  const processFile = async (file: File) => {
    const tempId = Math.random().toString(36).substring(7);
    try {
      setUploading(true);
      setProcessingFiles(prev => [...prev, { id: tempId, name: file.name }]);
      
      const response = await uploadPDF(file); 
      const minioUrl = response?.url || URL.createObjectURL(file);

      addUploadedFile({
        id: String(response.id),
        name: file.name,
        fileUrl: minioUrl,
        useForGeneration: true,
        status: response.status || "uploaded",
      });
    } catch (error) {
      toast.error("Upload failed");
      console.error(error);
    } finally {
      setProcessingFiles(prev => prev.filter(f => f.id !== tempId));
      setUploading(false);
    }
  };

  const handleFileUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    await processFile(file);
  };

  const handleDrop = async (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(false);

    const file = event.dataTransfer.files?.[0];
    if (!file || file.type !== "application/pdf") {
      toast.error("Please upload a PDF file");
      return;
    }
    await processFile(file);
  };

  const handleDeleteClick = (docId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setDocToDelete(docId);
  };

  const confirmDelete = async () => {
    if (!docToDelete) return;
    const docId = docToDelete;
    
    try {
      setDeletingId(docId);
      await deleteDocument(docId);
      
      // If the deleted file was the one currently open, close it
      const doc = uploadedFiles.find(f => f.id === docId);
      if (doc) {
        // Just clear the selected file safely
        // In the real code we can't easily check if it's the exact same without accessing selectedFile,
        // but removing it from state will hide it from manager anyway. We should clear selectedFile if it matches.
        // For simplicity, just call removeFile. If the user was viewing it, they will go back to the manager,
        // but wait, if they are viewing it, the PDFManager isn't even rendered!
        // So they can only delete from the list. 
      }
      
      removeFile(docId);
      toast.success("PDF deleted successfully");
    } catch (error) {
      console.error(error);
      toast.error("Failed to delete PDF");
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className={`flex h-full flex-col p-6 ${darkMode ? "bg-slate-950 text-slate-200" : "bg-transparent text-slate-800"}`}>
      <h2 className="mb-6 text-2xl font-bold text-center">PDF Manager</h2>
      
      {/* Nút Upload drag & drop */}
      <div className="mb-8">
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
          className={`rounded-2xl border-2 border-dashed p-8 transition ${
            dragging
              ? "border-indigo-500 bg-indigo-50 dark:bg-indigo-900/20"
              : darkMode 
                ? "border-slate-800 bg-slate-900 hover:border-slate-700" 
                : "border-slate-300 bg-white hover:border-slate-400 hover:bg-slate-50"
          }`}
        >
          <label className="flex cursor-pointer flex-col items-center justify-center">
            <input
              type="file"
              accept=".pdf"
              className="hidden"
              onChange={handleFileUpload}
            />
            <Upload
              size={40}
              className={`mb-3 ${darkMode ? "text-slate-500" : "text-slate-400"}`}
            />
            <p className={`font-medium ${darkMode ? "text-slate-300" : "text-slate-500"}`}>
              {uploading ? "Uploading..." : "Upload PDF"}
            </p>
            <p className={`mt-2 text-sm text-center ${darkMode ? "text-slate-500" : "text-slate-400"}`}>
              Drag & drop PDF here or click to browse
            </p>
          </label>
        </div>
      </div>

      {/* Danh sách PDF */}
      <div className="flex-1 overflow-y-auto space-y-3 pr-2 custom-scrollbar">
        {uploadedFiles.length === 0 && processingFiles.length === 0 ? (
          <div className={`text-center text-sm mt-10 ${darkMode ? "text-slate-500" : "text-slate-400"}`}>
            <div className="text-4xl mb-4 opacity-50">📄</div>
            No PDFs uploaded yet.<br />Upload a PDF to begin chatting.
          </div>
        ) : (
          <>
          {processingFiles.map(doc => (
            <div 
              key={doc.id} 
              className={`flex items-center justify-between rounded-xl border p-4 transition-all shadow-sm ${
                darkMode 
                  ? "bg-slate-900 border-indigo-500/30 shadow-indigo-500/10" 
                  : "bg-white border-indigo-200 shadow-indigo-200/50"
              }`}
            >
              <div className="flex-1 truncate font-medium flex items-center gap-3 pr-3 opacity-70">
                <span className="text-xl">📄</span>
                <span className={`truncate ${darkMode ? "text-slate-200" : "text-slate-700"}`}>
                  {doc.name}
                </span>
              </div>
              
              <div className="flex items-center justify-center gap-3 w-[60px]">
                <Loader2 className="animate-spin text-indigo-500" size={20} />
              </div>
            </div>
          ))}
          {uploadedFiles.map(doc => (
            <div 
              key={doc.id} 
              className={`flex items-center justify-between rounded-xl border p-4 transition-all shadow-sm hover:shadow-md ${
                darkMode 
                  ? "bg-slate-900 border-slate-800 hover:border-indigo-500/50" 
                  : "bg-white border-slate-200 hover:border-indigo-300"
              }`}
            >
              <div 
                className="flex-1 cursor-pointer truncate font-medium flex items-center gap-3 pr-3"
                onClick={() => setSelectedFile(doc.fileUrl)}
                title={doc.name}
              >
                <span className="text-xl">📄</span>
                <span className={`truncate ${darkMode ? "text-slate-200" : "text-slate-700"}`}>
                  {doc.name}
                </span>
              </div>
              
              <div className="flex items-center justify-center gap-3">
                {(!doc.status || doc.status === "ready") ? (
                  <input
                    type="checkbox"
                    className="h-5 w-5 cursor-pointer accent-indigo-600 rounded border-slate-300"
                    checked={doc.useForGeneration}
                    onChange={() => toggleFileGeneration(doc.id)}
                    title="Include in RAG context"
                  />
                ) : doc.status === "error" ? (
                  <div className="text-xs text-red-500 font-medium px-1">Error</div>
                ) : (
                  <Loader2 className="animate-spin text-indigo-500 h-5 w-5" />
                )}
                
                <button
                  onClick={(e) => handleDeleteClick(doc.id, e)}
                  disabled={deletingId === doc.id}
                  className={`p-1.5 rounded-md transition-colors ${
                    darkMode 
                      ? "text-slate-400 hover:text-red-400 hover:bg-slate-800" 
                      : "text-slate-400 hover:text-red-500 hover:bg-slate-100"
                  }`}
                  title="Delete PDF"
                >
                  <Trash2 size={18} className={deletingId === doc.id ? "opacity-50" : ""} />
                </button>
              </div>
            </div>
          ))}
          </>
        )}
      </div>
      <ConfirmModal
        isOpen={docToDelete !== null}
        title="Delete PDF"
        message="Are you sure you want to delete this PDF? This action cannot be undone."
        confirmText="Delete"
        cancelText="Cancel"
        onConfirm={confirmDelete}
        onCancel={() => setDocToDelete(null)}
        isDestructive={true}
      />
    </div>
  );
}