# 📚 Smart Academic Assistant

AI-powered academic Q&A system berbasis **RAG (Retrieval-Augmented Generation)** menggunakan **Anthropic Claude API**.

---

## 🏗️ Arsitektur Sistem

```
┌─────────────────────────────────────────────────────────┐
│                    FRONTEND (HTML/JS)                    │
│  ┌──────────┐  ┌──────────────┐  ┌───────────────────┐  │
│  │  Upload  │  │  Q&A Chat    │  │  Auto Summary     │  │
│  │  Dokumen │  │  Interface   │  │  Panel            │  │
│  └────┬─────┘  └──────┬───────┘  └────────┬──────────┘  │
└───────┼───────────────┼────────────────────┼────────────┘
        │               │                    │
        ▼               ▼                    ▼
┌─────────────────────────────────────────────────────────┐
│                  BACKEND (Flask API)                     │
│                                                          │
│  POST /api/upload   →  Ekstrak teks + chunking           │
│  POST /api/ask      →  RAG retrieval + generate answer   │
│  POST /api/summarize→  Auto summarization                │
│  GET  /api/documents→  List dokumen                      │
│  DELETE /api/delete →  Hapus dokumen                     │
└──────────────────────────────┬──────────────────────────┘
                               │
        ┌──────────────────────┼──────────────────────┐
        ▼                      ▼                      ▼
┌───────────────┐    ┌──────────────────┐   ┌────────────────┐
│  PyPDF2       │    │  Keyword-based   │   │  Anthropic     │
│  python-pptx  │    │  Chunked         │   │  Claude API    │
│  (Extraction) │    │  Retrieval       │   │  (Generation)  │
└───────────────┘    └──────────────────┘   └────────────────┘
```

---

## 📦 Struktur Folder

```
smart-academic-assistant/
├── backend/
│   ├── app.py              # Flask API server (file utama)
│   ├── requirements.txt    # Python dependencies
│   ├── .env.example        # Template konfigurasi
│   └── uploads/            # Folder penyimpanan file (dibuat otomatis)
│
├── frontend/
│   └── index.html          # UI lengkap (single file HTML/CSS/JS)
│
└── docs/
    └── README.md           # Dokumentasi ini
```

---

## ⚙️ Cara Instalasi & Menjalankan

### Prasyarat
- Python 3.10+
- Node.js (opsional, untuk live-server)
- Akun Anthropic (untuk API key)

### Langkah 1: Setup Backend

```bash
# Masuk ke folder backend
cd backend

# Buat virtual environment (direkomendasikan)
python -m venv venv

# Aktifkan virtual environment
# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate

# Install semua dependencies
pip install -r requirements.txt
```

### Langkah 2: Konfigurasi API Key

```bash
# Salin file template .env
cp .env.example .env

# Edit file .env, isi ANTHROPIC_API_KEY
# Dapatkan API key di: https://console.anthropic.com/
```

Isi file `.env`:
```
ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxxxxxxxxxxxxxx
```

### Langkah 3: Jalankan Backend

```bash
# Di folder backend/
python app.py
```

Output yang diharapkan:
```
🚀 Smart Academic Assistant API Server
📚 Mendukung: PDF, PPTX, TXT
🌐 Berjalan di: http://localhost:5000
```

### Langkah 4: Buka Frontend

Buka file `frontend/index.html` langsung di browser, atau gunakan live server:

```bash
# Dengan Python (dari folder frontend/)
python -m http.server 8080
# Buka: http://localhost:8080

# Atau dengan VS Code Live Server extension
# Klik kanan index.html → "Open with Live Server"
```

---

## 🔌 API Documentation

### POST /api/upload
Upload dokumen ke server.

**Request:** `multipart/form-data`
- `file`: File dokumen (PDF/PPTX/TXT)

**Response:**
```json
{
  "doc_id": "abc12345",
  "filename": "materi_ml.pdf",
  "chunk_count": 24,
  "char_count": 18432,
  "preview": "Machine Learning adalah..."
}
```

---

### POST /api/ask
Tanya jawab berdasarkan dokumen (RAG).

**Request Body:**
```json
{
  "question": "Jelaskan apa itu backpropagation?",
  "doc_ids": ["abc12345", "def67890"],
  "language": "id"
}
```

**Response:**
```json
{
  "answer": "Backpropagation adalah algoritma...",
  "sources": ["materi_ml.pdf"],
  "chunks_used": 3
}
```

---

### POST /api/summarize
Buat ringkasan otomatis dari dokumen.

**Request Body:**
```json
{
  "doc_id": "abc12345",
  "style": "detailed"
}
```

Style yang tersedia:
- `brief` — Ringkasan singkat 3-5 kalimat
- `detailed` — Ringkasan komprehensif dengan topik dan konsep kunci
- `bullet` — Format poin-poin terstruktur

**Response:**
```json
{
  "summary": "## Ringkasan Materi\n\n1. **Topik Utama**...",
  "filename": "materi_ml.pdf",
  "style": "detailed"
}
```

---

### GET /api/documents
Daftar semua dokumen yang sudah diupload.

**Response:**
```json
{
  "documents": [
    {
      "doc_id": "abc12345",
      "filename": "materi_ml.pdf",
      "chunk_count": 24
    }
  ]
}
```

---

### DELETE /api/delete/{doc_id}
Hapus dokumen berdasarkan ID.

---

## 🧠 Penjelasan Teknis

### 1. Text Extraction
Setiap format file ditangani oleh library khusus:
- **PDF** → `PyPDF2.PdfReader` membaca per-halaman
- **PPTX** → `python-pptx` membaca per-shape per-slide
- **TXT** → Built-in Python file reader

### 2. Text Chunking
Teks dipecah menggunakan strategi **paragraph-aware chunking**:
- Ukuran chunk: 1.500 karakter
- Overlap: 200 karakter (menjaga konteks antar chunk)
- Pecah di batas paragraf agar makna tidak terputus

### 3. Retrieval (RAG)
Saat pengguna bertanya, sistem mencari chunk yang relevan:
- Query diubah menjadi kata-kata kunci (tokenisasi sederhana)
- Stop words dihapus (yang, dan, the, is, dll.)
- Setiap chunk diberi skor berdasarkan jumlah keyword yang cocok
- Top-5 chunk dengan skor tertinggi dipilih sebagai konteks

> **Catatan**: Implementasi ini menggunakan keyword matching sederhana.
> Untuk production, gunakan **sentence-transformers** + **FAISS** untuk
> semantic search yang jauh lebih akurat.

### 4. Generation (LLM)
Konteks relevan + pertanyaan dikirim ke Claude API:
- Model: `claude-opus-4-5`
- System prompt menginstruksikan AI sebagai asisten akademik
- AI menjawab berdasarkan konteks, bukan pengetahuan umum

---

## 🚀 Pengembangan Lanjutan

### Upgrade Retrieval ke Semantic Search
```python
# Install: pip install sentence-transformers faiss-cpu
from sentence_transformers import SentenceTransformer
import faiss
import numpy as np

model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')

def embed_chunks(chunks):
    return model.encode(chunks)

def semantic_search(query, embeddings, chunks, top_k=5):
    query_emb = model.encode([query])
    # Gunakan cosine similarity
    scores = np.dot(embeddings, query_emb.T).flatten()
    top_indices = scores.argsort()[-top_k:][::-1]
    return [chunks[i] for i in top_indices]
```

### Persistent Storage dengan Database
```python
# Menggunakan SQLite untuk menyimpan dokumen antar restart
import sqlite3

def init_db():
    conn = sqlite3.connect("documents.db")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id TEXT PRIMARY KEY,
            filename TEXT,
            content TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
```

### Streaming Response
```python
# Tampilkan jawaban AI secara real-time (streaming)
@app.route("/api/ask-stream", methods=["POST"])
def ask_stream():
    def generate():
        with client.messages.stream(...) as stream:
            for text in stream.text_stream:
                yield f"data: {json.dumps({'text': text})}\n\n"
    return Response(generate(), mimetype="text/event-stream")
```

---

## 🛠️ Troubleshooting

| Error | Solusi |
|-------|--------|
| `ANTHROPIC_API_KEY not set` | Set API key di file `.env` |
| `ModuleNotFoundError: PyPDF2` | Jalankan `pip install -r requirements.txt` |
| `CORS error` | Pastikan `flask-cors` terinstall dan backend jalan di port 5000 |
| `PDF teks kosong` | PDF mungkin berupa scan/gambar, tidak bisa diekstrak teks |
| `Port 5000 sudah dipakai` | Ganti port di `app.py`: `app.run(port=5001)` |

---

## 📄 Lisensi
MIT License — Bebas digunakan untuk tujuan pendidikan.
