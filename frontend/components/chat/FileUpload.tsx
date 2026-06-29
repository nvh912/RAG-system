"use client";

import {
  useState,
  DragEvent,
} from "react";

import { Upload } from "lucide-react";

import toast from "react-hot-toast";

import { uploadPDF } from "@/services/upload";

type Props = {
  onSelectFile: (
    fileUrl: string
  ) => void;
};

export default function FileUpload({
  onSelectFile,
}: Props) {
  const [uploading, setUploading] =
    useState(false);

  const [dragging, setDragging] =
    useState(false);

  const processFile =
    async (file: File) => {
      try {
        setUploading(true);

        await uploadPDF(file);

        const fileURL =
          URL.createObjectURL(
            file
          );

        onSelectFile(fileURL);

        setUploading(false);
      } catch (error) {
        console.error(error);

        setUploading(false);

        toast.error("Upload failed");
      }
    };

  const handleFileChange =
    async (
      event: React.ChangeEvent<HTMLInputElement>
    ) => {
      const file =
        event.target.files?.[0];

      if (!file) return;

      await processFile(
        file
      );
    };

  const handleDrop =
    async (
      event: DragEvent<HTMLDivElement>
    ) => {
      event.preventDefault();

      setDragging(false);

      const file =
        event.dataTransfer
          .files?.[0];

      if (
        !file ||
        file.type !==
          "application/pdf"
      ) {
        toast.error(
          "Please upload a PDF file"
        );

        return;
      }

      await processFile(
        file
      );
    };

  return (
    <div className="border-b border-slate-200 p-4">
      <div
        onDragOver={(e) => {
          e.preventDefault();

          setDragging(true);
        }}
        onDragLeave={() =>
          setDragging(false)
        }
        onDrop={handleDrop}
        className={`rounded-2xl border-2 border-dashed p-8 transition ${
          dragging
            ? "border-indigo-500 bg-indigo-50"
            : "border-slate-300"
        }`}
      >
        <label className="flex cursor-pointer flex-col items-center justify-center">
          <input
            type="file"
            accept=".pdf"
            className="hidden"
            onChange={
              handleFileChange
            }
          />

          <Upload
            size={40}
            className="mb-3 text-slate-400"
          />

          <p className="font-medium text-slate-500">
            {uploading
              ? "Uploading..."
              : "Upload PDF"}
          </p>

          <p className="mt-2 text-sm text-slate-500">
            Drag & drop PDF here
            or click to browse
          </p>
        </label>
      </div>
    </div>
  );
}