# Backend Setup & Running Guide

Hướng dẫn cài đặt môi trường và khởi chạy ứng dụng Backend (FastAPI / Uvicorn).

## Yêu cầu tiên quyết
* Python 3.10 trở lên đã được cài đặt trên máy.

## Các bước khởi chạy
c
### 1. Kích hoạt môi trường ảo (Virtual Environment)
Tùy thuộc vào hệ điều hành bạn đang sử dụng, hãy chạy lệnh tương ứng:

* **Trên Windows:**
```bash
  .\venv\Scripts\activate
```

* **Trên macOS / Linux:**

```bash
  source venv/bin/activate
```

### 2. Cài đặt các thư viện cần thiết (Requirements)
Sau khi venv đã được kích hoạt, cài đặt dependencies:

```bash
pip install -r requirements.txt
```

### 3. Di chuyển vào thư mục backend và khởi chạy server
Di chuyển vào thư mục chứa mã nguồn backend và dùng Uvicorn để chạy ứng dụng:

```bash
cd backend
uvicorn main:app --reload
```