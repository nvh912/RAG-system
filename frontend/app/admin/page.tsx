"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/stores/authStore";
import ConfirmModal from "@/components/ui/ConfirmModal";
import toast from "react-hot-toast";
import api from "@/services/api";
import { Trash2, UserCog, ShieldAlert, ChevronDown, ChevronRight, File as FileIcon } from "lucide-react";

interface AdminDocument {
  id: string;
  name: string;
  uploadDate: string;
  url: string;
  status: string;
}

interface AdminUser {
  id: string;
  name: string;
  email: string;
  role: string;
  documents: AdminDocument[];
}

export default function AdminPage() {
  const router = useRouter();
  const { token, hydrated, loadAuth } = useAuthStore();

  const [users, setUsers] = useState<AdminUser[]>([]);
  const [expandedUsers, setExpandedUsers] = useState<Set<string>>(new Set());
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  
  // Modal states
  const [confirmModal, setConfirmModal] = useState<{
    isOpen: boolean;
    title: string;
    message: string;
    onConfirm: () => void;
  }>({
    isOpen: false,
    title: "",
    message: "",
    onConfirm: () => {},
  });

  useEffect(() => {
    loadAuth();
  }, [loadAuth]);

  useEffect(() => {
    if (hydrated && !token) {
      router.push("/login");
    }
  }, [hydrated, token, router]);

  const fetchUsers = async () => {
    try {
      setIsLoading(true);
      const res = await api.get("/admin/users");
      setUsers(res.data);
      setError(null);
    } catch (err: any) {
      console.error("Fetch users failed:", err);
      if (err.response?.status === 403) {
        setError("You do not have permission to view this page.");
      } else {
        setError("Failed to load admin data.");
      }
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (hydrated && token) {
      fetchUsers();
    }
  }, [hydrated, token]);

  const toggleUserExpand = (userId: string) => {
    const newExpanded = new Set(expandedUsers);
    if (newExpanded.has(userId)) {
      newExpanded.delete(userId);
    } else {
      newExpanded.add(userId);
    }
    setExpandedUsers(newExpanded);
  };

  const handleRoleChange = (userId: string, newRole: string) => {
    setConfirmModal({
      isOpen: true,
      title: "Change User Role",
      message: `Are you sure you want to change this user's role to ${newRole}?`,
      onConfirm: async () => {
        try {
          await api.put(`/admin/users/${userId}/role`, { role: newRole });
          toast.success("Role updated successfully");
          fetchUsers();
        } catch (err) {
          toast.error("Failed to update role");
        }
      }
    });
  };

  const handleDeleteUser = (userId: string, email: string) => {
    setConfirmModal({
      isOpen: true,
      title: "Delete User",
      message: `Are you sure you want to delete the user ${email}? All their documents will be permanently deleted.`,
      onConfirm: async () => {
        try {
          await api.delete(`/admin/users/${userId}`);
          toast.success("User deleted successfully");
          fetchUsers();
        } catch (err) {
          toast.error("Failed to delete user");
        }
      }
    });
  };

  const handleDeleteDocument = (docId: string, docName: string) => {
    setConfirmModal({
      isOpen: true,
      title: "Delete Document",
      message: `Are you sure you want to delete the document "${docName}"?`,
      onConfirm: async () => {
        try {
          await api.delete(`/admin/documents/${docId}`);
          toast.success("Document deleted successfully");
          fetchUsers();
        } catch (err) {
          toast.error("Failed to delete document");
        }
      }
    });
  };

  if (!hydrated) {
    return (
      <div className="flex h-screen items-center justify-center bg-slate-50 dark:bg-slate-950">
        <div className="text-slate-500">Authenticating...</div>
      </div>
    );
  }

  if (!token) return null;

  if (error) {
    return (
      <div className="flex h-screen flex-col items-center justify-center bg-slate-50 dark:bg-slate-950 p-8">
        <ShieldAlert size={64} className="text-red-500 mb-4" />
        <h2 className="text-2xl font-bold text-slate-800 dark:text-slate-200 mb-2">Access Denied</h2>
        <p className="text-slate-600 dark:text-slate-400 mb-6">{error}</p>
        <button
          onClick={() => router.push("/chat")}
          className="rounded-lg bg-indigo-600 px-6 py-3 font-medium text-white shadow-sm hover:bg-indigo-700"
        >
          Return to Chat
        </button>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 p-8 dark:bg-slate-950">
      <div className="mx-auto max-w-5xl">
        {/* Header */}
        <div className="mb-8 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold text-slate-800 dark:text-white flex items-center gap-3">
              <ShieldAlert className="text-indigo-500" /> System Admin
            </h1>
            <p className="mt-2 text-slate-500">
              Manage users, roles, and documents across the system.
            </p>
          </div>
          <button
            onClick={() => router.push("/chat")}
            className="rounded-lg border border-slate-200 bg-white px-4 py-2 font-medium text-slate-700 shadow-sm transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
          >
            ← Back to Chat
          </button>
        </div>

        {/* Users List */}
        <div className="rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900 overflow-hidden">
          <div className="border-b border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-800/50">
            <h2 className="text-lg font-semibold text-slate-700 dark:text-slate-200 flex items-center gap-2">
              <UserCog size={20} /> User Management
            </h2>
          </div>
          
          <div className="p-4">
            {isLoading ? (
              <div className="py-12 text-center text-slate-500">Loading users data...</div>
            ) : users.length === 0 ? (
              <div className="py-12 text-center text-slate-500">No users found.</div>
            ) : (
              <div className="space-y-4">
                {users.map((user) => (
                  <div key={user.id} className="rounded-lg border border-slate-200 dark:border-slate-700 overflow-hidden">
                    {/* User Row */}
                    <div 
                      className={`flex flex-col sm:flex-row sm:items-center justify-between p-4 cursor-pointer transition-colors ${expandedUsers.has(user.id) ? 'bg-slate-50 dark:bg-slate-800/30' : 'bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800/50'}`}
                      onClick={() => toggleUserExpand(user.id)}
                    >
                      <div className="flex items-center gap-3 mb-3 sm:mb-0">
                        {expandedUsers.has(user.id) ? <ChevronDown size={20} className="text-slate-400" /> : <ChevronRight size={20} className="text-slate-400" />}
                        <div>
                          <div className="font-semibold text-slate-800 dark:text-slate-200">{user.name}</div>
                          <div className="text-sm text-slate-500">{user.email}</div>
                        </div>
                        {user.role === 'admin' && (
                          <span className="ml-2 inline-flex items-center rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-medium text-indigo-800 dark:bg-indigo-900/30 dark:text-indigo-400">
                            Admin
                          </span>
                        )}
                      </div>
                      
                      <div className="flex items-center gap-2 ml-8 sm:ml-0" onClick={e => e.stopPropagation()}>
                        <div className="text-sm text-slate-500 mr-4">
                          {user.documents.length} files
                        </div>
                        
                        <select 
                          value={user.role}
                          onChange={(e) => handleRoleChange(user.id, e.target.value)}
                          className="text-sm rounded-md border-slate-300 shadow-sm focus:border-indigo-500 focus:ring-indigo-500 dark:bg-slate-800 dark:border-slate-600 dark:text-white"
                        >
                          <option value="user">User</option>
                          <option value="admin">Admin</option>
                        </select>
                        
                        <button
                          onClick={() => handleDeleteUser(user.id, user.email)}
                          className="p-2 text-slate-400 hover:text-red-500 hover:bg-red-50 dark:hover:bg-red-900/20 rounded-md transition-colors"
                          title="Delete User"
                        >
                          <Trash2 size={18} />
                        </button>
                      </div>
                    </div>
                    
                    {/* User's Documents List */}
                    {expandedUsers.has(user.id) && (
                      <div className="border-t border-slate-100 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/50 p-4 pl-12">
                        <h4 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-3">Uploaded Documents</h4>
                        
                        {user.documents.length === 0 ? (
                          <div className="text-sm text-slate-400 italic">No documents uploaded.</div>
                        ) : (
                          <div className="space-y-2">
                            {user.documents.map((doc) => (
                              <div key={doc.id} className="flex items-center justify-between bg-white dark:bg-slate-800 p-3 rounded-md border border-slate-200 dark:border-slate-700">
                                <div className="flex items-center gap-3 overflow-hidden">
                                  <FileIcon size={16} className="text-indigo-400 flex-shrink-0" />
                                  <span className="text-sm font-medium text-slate-700 dark:text-slate-300 truncate">{doc.name}</span>
                                  
                                  {doc.status === "ready" && <span className="text-xs text-green-500 flex-shrink-0">Ready</span>}
                                  {doc.status === "ingesting" && <span className="text-xs text-blue-500 flex-shrink-0">Processing</span>}
                                  {doc.status === "error" && <span className="text-xs text-red-500 flex-shrink-0">Error</span>}
                                </div>
                                
                                <button
                                  onClick={() => handleDeleteDocument(doc.id, doc.name)}
                                  className="p-1.5 text-slate-400 hover:text-red-500 hover:bg-red-50 dark:hover:bg-red-900/20 rounded-md transition-colors ml-4 flex-shrink-0"
                                  title="Delete Document"
                                >
                                  <Trash2 size={16} />
                                </button>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      <ConfirmModal
        isOpen={confirmModal.isOpen}
        title={confirmModal.title}
        message={confirmModal.message}
        confirmText="Confirm"
        cancelText="Cancel"
        onConfirm={confirmModal.onConfirm}
        onCancel={() => setConfirmModal({ ...confirmModal, isOpen: false })}
        isDestructive={true}
      />
    </div>
  );
}