#!/data/data/com.termux/files/usr/bin/bash
set -e

echo "=== تثبيت Bone AI ==="

echo "[1/5] تحديث الباكدجات..."
pkg update -y && pkg upgrade -y

echo "[2/5] تثبيت المتطلبات..."
pkg install -y git python llama-cpp wget

echo "[3/5] تحميل أكواد Bone من GitHub..."
cd ~
if [ -d "bone" ]; then
    echo "مجلد bone موجود بالفعل، هنحدثه بس."
    cd bone
    git pull origin main
else
    git clone https://github.com/ebrahimmohamed200765-png/bone-ai.git bone
    cd bone
fi

echo "[4/5] تحميل الموديل (حوالي 1GB، ياخد وقت حسب النت)..."
if [ ! -f model.gguf ]; then
    wget -c https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf -O model.gguf
else
    echo "الموديل موجود بالفعل."
fi

echo "[5/5] إضافة اختصار 'bone'..."
chmod +x ~/bone/start.sh
if ! grep -q 'alias bone=' ~/.bashrc 2>/dev/null; then
    echo 'alias bone="bash ~/bone/start.sh"' >> ~/.bashrc
fi

echo ""
echo "=== تم التثبيت بنجاح ==="
echo "اكتب الأمر: bone"
echo "أو اعمل: source ~/.bashrc ثم اكتب bone"
