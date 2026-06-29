"use client";

import { useEffect, useRef, useState } from "react";
import {
  Document,
  Page,
  pdfjs,
} from "react-pdf";

import "react-pdf/dist/Page/AnnotationLayer.css";
import "react-pdf/dist/Page/TextLayer.css";

pdfjs.GlobalWorkerOptions.workerSrc =
  `//unpkg.com/pdfjs-dist@${pdfjs.version}/build/pdf.worker.min.mjs`;

type Props = {
  file?: string;
  currentPage: number;
  highlightText?: string;
};

export default function PDFViewer({
  file,
  currentPage,
  highlightText,
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [containerWidth, setContainerWidth] = useState<number>(350);
  const [numPages, setNumPages] = useState<number>();

  useEffect(() => {
    const observer = new ResizeObserver((entries) => {
      if (entries[0]) {
        // Subtract padding to ensure it fits perfectly, account for scrollbar
        setContainerWidth(entries[0].contentRect.width - 32); 
      }
    });

    if (containerRef.current) {
      observer.observe(containerRef.current);
    }

    return () => observer.disconnect();
  }, []);

  // Scroll to current page when citation is clicked
  useEffect(() => {
    if (currentPage && numPages) {
      const pageElement = document.getElementById(`pdf-page-${currentPage}`);
      if (pageElement) {
        pageElement.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }
  }, [currentPage, numPages]);

  function onDocumentLoadSuccess({ numPages }: { numPages: number }) {
    setNumPages(numPages);
  }

  if (!file) {
    return (
      <div className="flex h-full items-center justify-center text-slate-400">
        <div className="text-center">
          <div className="text-5xl">📄</div>
          <div className="mt-4 text-lg font-semibold">No PDF Selected</div>
          <div className="mt-2 text-sm text-slate-500">Upload a PDF to begin chatting</div>
        </div>
      </div>
    );
  }

  return (
    <div ref={containerRef} className="relative flex h-full flex-col overflow-auto p-4 custom-scrollbar bg-slate-200/50 dark:bg-slate-900/50 items-center">
      {highlightText && (
        <div className="sticky top-4 left-0 right-0 z-50 mx-auto w-11/12 max-w-[300px] rounded-xl bg-yellow-300 p-3 text-sm shadow-xl text-slate-800">
          <div className="font-semibold mb-1 flex items-center justify-between">
            <span>Highlight (Trang {currentPage})</span>
          </div>
          <div className="max-h-24 overflow-y-auto">
            {highlightText}
          </div>
        </div>
      )}

      <Document
        file={file}
        onLoadSuccess={onDocumentLoadSuccess}
        loading={
          <div className="mt-10 text-slate-500 font-medium flex items-center gap-2">
            <span className="animate-pulse">Loading PDF...</span>
          </div>
        }
        error={
          <div className="mt-10 text-red-500 font-medium bg-red-50 p-4 rounded-lg">
            Failed to load PDF
          </div>
        }
        className="flex flex-col items-center gap-4 py-4"
      >
        {numPages ? (
          Array.from(new Array(numPages), (el, index) => (
            <div 
              key={`page_${index + 1}`} 
              id={`pdf-page-${index + 1}`}
              className="bg-white shadow-sm transition-all duration-300 mb-2"
            >
              <Page
                pageNumber={index + 1}
                width={containerWidth}
                renderTextLayer={true}
                renderAnnotationLayer={true}
              />
            </div>
          ))
        ) : null}
      </Document>
    </div>
  );
}