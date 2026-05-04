#!/bin/bash
# ============================================
# start.sh — Script untuk menjalankan backend
# Cara pakai: chmod +x start.sh && ./start.sh
# ============================================

echo "🚀 Smart Academic Assistant — Starting..."
echo ""

# Cek apakah Python ada
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 tidak ditemukan. Install dulu!"
    exit 1
fi

# Cek apakah .env ada
if [ ! -f "backend/.env" ]; then
    echo "⚠️  File .env tidak ditemukan."
    echo "   Membuat dari template..."
    cp backend/.env.example backend/.env
    echo "   ✏️  Edit backend/.env dan isi ANTHROPIC_API_KEY kamu!"
    echo ""
fi

# Install dependencies jika belum
echo "📦 Mengecek dependencies..."
cd backend
pip install -r requirements.txt -q

# Jalankan server
echo ""
echo "✅ Starting server di http://localhost:5000"
echo "🌐 Buka frontend/index.html di browser kamu"
echo "   (Ctrl+C untuk berhenti)"
echo ""
python app.py
