# Advanced RAG Chatbot System

A full-stack Retrieval-Augmented Generation (RAG) web application that allows users to upload PDF documents and converse with an AI assistant (powered by Llama 3) based on the contents of those documents.

## 🏗️ System Architecture

The system is built using a modern microservices architecture and is fully containerized using Docker.

1. **Frontend (Next.js & React)**
   - **Tech Stack:** Next.js 14, TailwindCSS, Zustand (State Management), React-PDF.
   - **Features:** Responsive UI, Streaming AI responses, built-in PDF viewer with citation highlights, dark mode, and admin dashboard.

2. **Backend (FastAPI)**
   - **Tech Stack:** FastAPI, SQLAlchemy, LangChain, PyMuPDF.
   - **Features:** RESTful API, JWT Authentication, Document Processing, Vector Embeddings, RAG Generation pipeline.

3. **Database (PostgreSQL)**
   - Stores relational data including Users, Chat Sessions, Messages, and Document Metadata.

4. **Vector Database (Qdrant)**
   - Stores dense vector embeddings of PDF chunks for ultra-fast semantic search and retrieval.

5. **Object Storage (MinIO)**
   - An S3-compatible local object storage server that safely stores the raw uploaded PDF files.

6. **Reverse Proxy (Nginx)**
   - Handles API request routing and manages large file uploads (`client_max_body_size 100M`).

7. **AI & Embeddings**
   - **LLM:** `llama-3.3-70b-versatile` via **Groq API** for lightning-fast text generation.
   - **Embeddings:** `all-MiniLM-L6-v2` via HuggingFace for accurate document vectorization.

## 🚀 Prerequisites

- **Docker Desktop** (or Docker Engine + Docker Compose)
- **Node.js** (v18+, optional but recommended for local frontend development)
- **Groq API Key** (Free from [console.groq.com](https://console.groq.com/))

## ⚙️ Setup & Installation

**1. Clone the repository**
```bash
git clone <repository-url>
cd THPTHTAI
```

**2. Configure Environment Variables**
Create a `.env` file in the root directory and add your Groq API Key:
```env
GROQ_API_KEY=your_groq_api_key_here
```

**3. Start the Backend Infrastructure**
Start all background services (Postgres, MinIO, Qdrant, Nginx, and FastAPI) using Docker Compose:
```bash
docker-compose up -d --build
```

**4. Start the Frontend (Development Mode)**
*(Note: Running the frontend locally via npm is recommended for better hot-reloading performance and to avoid Docker file-sync issues on Windows)*
```bash
cd frontend
npm install
npm run dev
```

## 🌐 Accessing the System

Once everything is running, you can access the various services at:

- **Web Application (Frontend):** [http://localhost:3000](http://localhost:3000)
- **Backend API Docs (Swagger):** [http://localhost:8000/docs](http://localhost:8000/docs)
- **MinIO Console:** [http://localhost:9001](http://localhost:9001) (User: `minioadmin` / Pass: `minioadmin`)

## 🔑 Default Roles & Accounts

When registering a new account, the default role is `user`. 
To access the **Admin Dashboard** (`http://localhost:3000/admin`), you must change a user's role to `admin` directly in the PostgreSQL database:
```sql
UPDATE users SET role = 'admin' WHERE username = 'your_username';
```
*(Admins have the ability to view all system users, delete user accounts, and manage/delete uploaded PDF documents across the system).*

## 📖 Key Features & Workflows

- **Document Ingestion:** Users upload PDFs -> Stored safely in MinIO -> Parsed and chunked in the background -> Embedded using `all-MiniLM-L6-v2` -> Vectors stored in Qdrant.
- **RAG Chat Flow:** User asks question -> Backend rewrites question for context -> Semantically searches Qdrant for top-K chunks -> Passes chunks as context to Llama 3 -> Streams response back to UI.
- **Interactive Source Citation:** The AI quotes exact pages. Clicking a citation in the chat UI automatically opens the PDF Viewer, jumps to that specific page, and highlights the relevant context.

## 🧹 Teardown
To stop all services and preserve data:
```bash
docker-compose down
```
To stop and **wipe all data** (Reset databases):
```bash
docker-compose down -v
```
