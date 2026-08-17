@echo off
echo ========================================
echo 🚀 Starting Remote Access Server
echo ========================================
cd server
pip install -r requirements.txt
python app.py
pause