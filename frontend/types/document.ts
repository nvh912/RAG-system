export type DocumentStatus = "uploaded" | "ready" | "ingesting" | "error";

export interface Document {
  id: string;
  name: string;
  uploadDate: string;
  url: string;
  status: DocumentStatus;
}