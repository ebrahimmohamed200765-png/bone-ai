#!/data/data/com.termux/files/usr/bin/bash
cd ~/bone

if ! pgrep -f llama-server > /dev/null; then
    echo "جاري تشغيل السيرفر، استنى شوية..."
    llama-server -m model.gguf -c 2048 --cache-type-k q8_0 --cache-type-v q8_0 -t 8 --port 8080 > server.log 2>&1 &
    sleep 15
else
    echo "السيرفر شغال خلاص."
fi

python3 ~/bone/menu.py
