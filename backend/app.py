"""
Smart Academic Assistant - Backend
===================================
Flask API server yang menangani:
- Upload dokumen (PDF, PPTX, TXT)
- Ekstraksi teks dari dokumen
- Q&A berbasis RAG (Retrieval-Augmented Generation)
- Ringkasan otomatis menggunakan Groq API (GRATIS!)
"""

import os
import json
import uuid
import re
from pathlib import Path
from flask import Flask, request, jsonify
from flask_cors import CORS
from groq import Groq
from dotenv import load_dotenv

# Load .env file
load_dotenv()

# ──────────────────────────────────────────────
# Konfigurasi Aplikasi
# ──────────────────────────────────────────────
app = Flask(__name__)
CORS(app)  # Izinkan request dari frontend (berbeda port)

UPLOAD_FOLDER = Path("uploads")
UPLOAD_FOLDER.mkdir(exist_ok=True)

# In-memory storage untuk menyimpan dokumen yang sudah di-upload
documents_store = {}  # {doc_id: {"filename": str, "chunks": [str], "full_text": str}}

# Inisialisasi Groq client (GRATIS!)
# API key diambil dari environment variable GROQ_API_KEY
client = Groq(api_key=os.environ.get("GROQ_API_KEY"))


# ──────────────────────────────────────────────
# Utilitas: Ekstraksi Teks
# ──────────────────────────────────────────────

def extract_text_from_pdf(filepath: str) -> str:
    """
    Ekstrak semua teks dari file PDF menggunakan PyPDF2.
    Menggabungkan teks dari semua halaman menjadi satu string.
    """
    try:
        import PyPDF2
        text = ""
        with open(filepath, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            for page_num, page in enumerate(reader.pages):
                page_text = page.extract_text()
                if page_text:
                    text += f"\n--- Halaman {page_num + 1} ---\n{page_text}"
        return text.strip()
    except ImportError:
        return "Error: Library PyPDF2 tidak terinstall. Jalankan: pip install PyPDF2"
    except Exception as e:
        return f"Error membaca PDF: {str(e)}"


def extract_text_from_pptx(filepath: str) -> str:
    """
    Ekstrak teks dari file PowerPoint (.pptx).
    Mengambil teks dari setiap slide beserta nomor slide-nya.
    """
    try:
        from pptx import Presentation
        text = ""
        prs = Presentation(filepath)
        for slide_num, slide in enumerate(prs.slides, 1):
            slide_text = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    slide_text.append(shape.text.strip())
            if slide_text:
                text += f"\n--- Slide {slide_num} ---\n" + "\n".join(slide_text)
        return text.strip()
    except ImportError:
        return "Error: Library python-pptx tidak terinstall. Jalankan: pip install python-pptx"
    except Exception as e:
        return f"Error membaca PPTX: {str(e)}"


def extract_text_from_txt(filepath: str) -> str:
    """Baca file teks biasa (.txt)."""
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def extract_text(filepath: str, filename: str) -> str:
    """
    Router fungsi ekstraksi teks berdasarkan ekstensi file.
    Mendukung: PDF, PPTX, TXT
    """
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        return extract_text_from_pdf(filepath)
    elif ext in [".pptx", ".ppt"]:
        return extract_text_from_pptx(filepath)
    elif ext in [".txt", ".md"]:
        return extract_text_from_txt(filepath)
    else:
        return f"Format file '{ext}' tidak didukung."


# ──────────────────────────────────────────────
# Utilitas: Chunking (Memecah Teks)
# ──────────────────────────────────────────────

def chunk_text(text: str, chunk_size: int = 1500, overlap: int = 200) -> list[str]:
    """
    Memecah teks panjang menjadi potongan-potongan (chunks) yang lebih kecil.
    
    Strategi:
    1. Coba memecah berdasarkan paragraf (baris kosong)
    2. Jika paragraf terlalu panjang, pecah berdasarkan karakter
    3. Gunakan overlap untuk menjaga konteks antar chunk
    
    Args:
        text: Teks lengkap yang akan dipecah
        chunk_size: Ukuran maksimal setiap chunk (karakter)
        overlap: Jumlah karakter yang tumpang tindih antar chunk
    
    Returns:
        List of string chunks
    """
    # Pecah berdasarkan paragraf terlebih dahulu
    paragraphs = re.split(r'\n\s*\n', text)
    
    chunks = []
    current_chunk = ""
    
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        
        # Jika menambahkan paragraf ini tidak melebihi chunk_size
        if len(current_chunk) + len(para) + 2 <= chunk_size:
            current_chunk += "\n\n" + para if current_chunk else para
        else:
            # Simpan chunk saat ini jika ada isinya
            if current_chunk:
                chunks.append(current_chunk)
                # Mulai chunk baru dengan overlap dari akhir chunk sebelumnya
                current_chunk = current_chunk[-overlap:] + "\n\n" + para
            else:
                # Paragraf terlalu panjang, pecah paksa
                while len(para) > chunk_size:
                    chunks.append(para[:chunk_size])
                    para = para[chunk_size - overlap:]
                current_chunk = para
    
    # Tambahkan sisa teks
    if current_chunk:
        chunks.append(current_chunk)
    
    return [c for c in chunks if c.strip()]


def find_relevant_chunks(query: str, chunks: list[str], top_k: int = 5) -> list[str]:
    """
    Mencari chunk yang paling relevan dengan query menggunakan simple keyword matching.
    
    Di production, gunakan:
    - Sentence Transformers untuk embedding semantik
    - FAISS atau pgvector untuk pencarian vektor
    - Cosine similarity untuk ranking
    
    Args:
        query: Pertanyaan dari pengguna
        chunks: List semua chunk dokumen
        top_k: Jumlah chunk paling relevan yang dikembalikan
    
    Returns:
        List of top_k most relevant chunks
    """
    # Tokenisasi sederhana: pecah query menjadi kata-kata kunci
    query_words = set(query.lower().split())
    # Hapus stop words umum Bahasa Indonesia dan Inggris
    stop_words = {"yang", "dan", "di", "ke", "dari", "untuk", "dengan", "adalah",
                  "the", "a", "an", "is", "are", "in", "on", "at", "to", "for",
                  "of", "and", "or", "but", "it", "this", "that", "be", "as"}
    query_words -= stop_words
    
    # Hitung skor relevansi setiap chunk
    scored_chunks = []
    for i, chunk in enumerate(chunks):
        chunk_lower = chunk.lower()
        score = sum(1 for word in query_words if word in chunk_lower)
        # Bonus jika kata-kata muncul berurutan (frase)
        if len(query_words) > 1:
            query_phrase = query.lower()
            if query_phrase in chunk_lower:
                score += 5
        scored_chunks.append((score, i, chunk))
    
    # Urutkan berdasarkan skor, ambil top_k
    scored_chunks.sort(key=lambda x: x[0], reverse=True)
    return [chunk for score, _, chunk in scored_chunks[:top_k] if score > 0 or len(scored_chunks) <= top_k]

# ──────────────────────────────────────────────
# API Endpoints
# ──────────────────────────────────────────────

@app.route("/api/upload", methods=["POST"])
def upload_document():
    """
    Endpoint: Upload Dokumen
    
    Menerima file dokumen, mengekstrak teksnya, dan menyimpannya
    dalam dokumen_store untuk digunakan dalam Q&A.
    
    Request: multipart/form-data dengan field "file"
    Response: JSON {doc_id, filename, chunk_count, preview}
    """
    if "file" not in request.files:
        return jsonify({"error": "Tidak ada file yang dikirim"}), 400
    
    file = request.files["file"]
    if not file.filename:
        return jsonify({"error": "Nama file kosong"}), 400
    
    # Validasi ekstensi file
    allowed_extensions = {".pdf", ".pptx", ".ppt", ".txt", ".md"}
    ext = Path(file.filename).suffix.lower()
    if ext not in allowed_extensions:
        return jsonify({"error": f"Format '{ext}' tidak didukung. Gunakan: PDF, PPTX, TXT"}), 400
    
    # Simpan file sementara
    doc_id = str(uuid.uuid4())[:8]
    save_path = UPLOAD_FOLDER / f"{doc_id}_{file.filename}"
    file.save(str(save_path))
    
    # Ekstrak teks dari dokumen
    full_text = extract_text(str(save_path), file.filename)
    
    if full_text.startswith("Error") or full_text.startswith("Format"):
        os.remove(str(save_path))
        return jsonify({"error": full_text}), 400
    
    if not full_text.strip():
        return jsonify({"error": "Dokumen kosong atau teks tidak bisa diekstrak"}), 400
    
    # Pecah teks menjadi chunks untuk retrieval
    chunks = chunk_text(full_text)
    
    # Simpan di memory store
    documents_store[doc_id] = {
        "filename": file.filename,
        "chunks": chunks,
        "full_text": full_text,
        "filepath": str(save_path)
    }
    
    return jsonify({
        "doc_id": doc_id,
        "filename": file.filename,
        "chunk_count": len(chunks),
        "char_count": len(full_text),
        "preview": full_text[:300] + "..." if len(full_text) > 300 else full_text
    })


@app.route("/api/documents", methods=["GET"])
def list_documents():
    """
    Endpoint: Daftar Dokumen
    
    Mengembalikan daftar semua dokumen yang sudah di-upload.
    Response: JSON {documents: [{doc_id, filename, chunk_count}]}
    """
    docs = [
        {
            "doc_id": doc_id,
            "filename": info["filename"],
            "chunk_count": len(info["chunks"])
        }
        for doc_id, info in documents_store.items()
    ]
    return jsonify({"documents": docs})


@app.route("/api/ask", methods=["POST"])
def ask_question():
    """
    Endpoint: Tanya Jawab (RAG)
    
    Flow:
    1. Terima pertanyaan + doc_ids dari pengguna
    2. Cari chunk yang relevan dari dokumen terpilih
    3. Kirim konteks + pertanyaan ke Claude API
    4. Kembalikan jawaban yang dihasilkan
    
    Request Body:
    {
        "question": "Jelaskan backpropagation",
        "doc_ids": ["abc123", "def456"],  // dokumen yang dijadikan referensi
        "language": "id"  // "id" atau "en"
    }
    """
    data = request.get_json()
    if not data:
        return jsonify({"error": "Request body harus JSON"}), 400
    
    question = data.get("question", "").strip()
    doc_ids = data.get("doc_ids", [])
    language = data.get("language", "id")
    
    if not question:
        return jsonify({"error": "Pertanyaan tidak boleh kosong"}), 400
    
    if not doc_ids:
        return jsonify({"error": "Pilih minimal satu dokumen"}), 400
    
    # Validasi doc_ids
    valid_docs = {did: documents_store[did] for did in doc_ids if did in documents_store}
    if not valid_docs:
        return jsonify({"error": "Dokumen tidak ditemukan"}), 404
    
    # ── Retrieval: Cari chunk yang relevan ──
    all_relevant_chunks = []
    for doc_id, doc_info in valid_docs.items():
        relevant = find_relevant_chunks(question, doc_info["chunks"], top_k=3)
        for chunk in relevant:
            all_relevant_chunks.append(f"[Dari: {doc_info['filename']}]\n{chunk}")
    
    # Jika tidak ada chunk relevan, ambil chunk pertama dari setiap dokumen
    if not all_relevant_chunks:
        for doc_id, doc_info in valid_docs.items():
            if doc_info["chunks"]:
                all_relevant_chunks.append(
                    f"[Dari: {doc_info['filename']}]\n{doc_info['chunks'][0]}"
                )
    
    context = "\n\n---\n\n".join(all_relevant_chunks[:6])  # Maksimal 6 chunk
    
    # ── Generation: Kirim ke Claude API ──
    lang_instruction = "Jawab dalam Bahasa Indonesia." if language == "id" else "Answer in English."
    
    system_prompt = f"""Kamu adalah asisten akademik yang cerdas dan membantu mahasiswa memahami materi kuliah.
{lang_instruction}

Tugasmu:
1. Jawab pertanyaan berdasarkan konteks materi yang diberikan
2. Jika jawabannya ada di konteks, berikan penjelasan yang detail dan mudah dipahami
3. Gunakan contoh jika membantu pemahaman
4. Jika pertanyaan tidak bisa dijawab dari konteks, katakan dengan jujur
5. Sertakan referensi halaman/slide jika tersedia di konteks

Format jawaban:
- Gunakan poin-poin jika ada beberapa konsep
- Gunakan **teks tebal** untuk istilah penting
- Sertakan contoh konkret jika relevan"""

    user_message = f"""Konteks Materi Kuliah:
{context}

Pertanyaan: {question}"""
    
    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",  # Model gratis dari Groq
            max_tokens=1500,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ]
        )
        
        answer = response.choices[0].message.content
        
        return jsonify({
            "answer": answer,
            "sources": [documents_store[did]["filename"] for did in doc_ids if did in documents_store],
            "chunks_used": len(all_relevant_chunks)
        })
    
    except Exception as e:
        return jsonify({"error": f"Error dari AI: {str(e)}"}), 500


@app.route("/api/summarize", methods=["POST"])
def summarize_document():
    """
    Endpoint: Ringkasan Otomatis
    
    Membuat ringkasan komprehensif dari dokumen yang dipilih.
    
    Request Body:
    {
        "doc_id": "abc123",
        "style": "brief"  // "brief", "detailed", "bullet"
    }
    """
    data = request.get_json()
    doc_id = data.get("doc_id", "")
    style = data.get("style", "detailed")
    
    if doc_id not in documents_store:
        return jsonify({"error": "Dokumen tidak ditemukan"}), 404
    
    doc_info = documents_store[doc_id]
    
    # Ambil sampel teks untuk ringkasan (batasi agar tidak melebihi context window)
    # Ambil dari awal, tengah, dan akhir dokumen
    full_text = doc_info["full_text"]
    max_chars = 8000
    
    if len(full_text) <= max_chars:
        text_sample = full_text
    else:
        # Strategi sampling: 40% awal, 30% tengah, 30% akhir
        start = full_text[:int(max_chars * 0.4)]
        mid_start = len(full_text) // 2 - int(max_chars * 0.15)
        middle = full_text[mid_start:mid_start + int(max_chars * 0.3)]
        end = full_text[-int(max_chars * 0.3):]
        text_sample = f"{start}\n\n[... bagian tengah ...]\n\n{middle}\n\n[... akhir ...]\n\n{end}"
    
    # Tentukan instruksi berdasarkan style
    style_instructions = {
        "brief": "Buat ringkasan singkat 3-5 kalimat yang menangkap inti dokumen.",
        "detailed": "Buat ringkasan komprehensif yang mencakup: (1) Topik utama, (2) Konsep-konsep kunci, (3) Poin-poin penting, (4) Kesimpulan.",
        "bullet": "Buat ringkasan dalam format poin-poin bullet yang terstruktur, kelompokkan berdasarkan topik."
    }
    
    instruction = style_instructions.get(style, style_instructions["detailed"])
    
    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",  # Model gratis dari Groq
            max_tokens=1000,
            messages=[{
                "role": "user",
                "content": f"""Dokumen: {doc_info['filename']}

Isi dokumen:
{text_sample}

Instruksi: {instruction}
Jawab dalam Bahasa Indonesia."""
            }]
        )
        
        return jsonify({
            "summary": response.choices[0].message.content,
            "filename": doc_info["filename"],
            "style": style
        })
    
    except Exception as e:
        return jsonify({"error": f"Error dari AI: {str(e)}"}), 500


@app.route("/api/delete/<doc_id>", methods=["DELETE"])
def delete_document(doc_id):
    """
    Endpoint: Hapus Dokumen
    Menghapus dokumen dari memory store dan file system.
    """
    if doc_id not in documents_store:
        return jsonify({"error": "Dokumen tidak ditemukan"}), 404
    
    # Hapus file fisik
    filepath = documents_store[doc_id].get("filepath")
    if filepath and os.path.exists(filepath):
        os.remove(filepath)
    
    # Hapus dari store
    del documents_store[doc_id]
    
    return jsonify({"message": "Dokumen berhasil dihapus"})


@app.route("/api/health", methods=["GET"])
def health_check():
    """Endpoint health check untuk verifikasi server berjalan."""
    return jsonify({"status": "ok", "message": "Smart Academic Assistant API berjalan"})


# ──────────────────────────────────────────────
# Entry Point
# ──────────────────────────────────────────────

if __name__ == "__main__":
    print("🚀 Smart Academic Assistant API Server")
    print("📚 Mendukung: PDF, PPTX, TXT")
    print("🌐 Berjalan di: http://localhost:5000")
    print("⚠️  Pastikan ANTHROPIC_API_KEY sudah di-set!")
    app.run(debug=True, port=5000)
