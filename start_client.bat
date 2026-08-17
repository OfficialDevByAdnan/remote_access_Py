@echo off
echo ========================================
echo 💻 Starting Remote Access Client
echo ========================================
cd client
pip install -r requirements.txt
python main.py
pause