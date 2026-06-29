import api from "./api";
import { Document } from "@/types/document";

/* t danh sách tài liệu từ máy chủ.
 * @returns Promise chứa mảng các đối tượng Document.
 */
export const fetchDocuments = async (): Promise<Document[]> => {
  const response = await api.get("/document");
  return response.data;
};

/* Gửi yêu cầu xóa tài liệu dựa trên ID.
 * @param id - Mã định danh của tài liệu cần xóa.
 */
export const deleteDocument = async (id: string): Promise<void> => {
  await api.delete(`/document/${id}`);
};