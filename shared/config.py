"""
Shared Configuration
"""

import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

SERVER_IP = os.getenv("SERVER_IP", "192.168.1.100")
SERVER_PORT = int(os.getenv("SERVER_PORT", "5000"))

SERVER_URL = f"http://{SERVER_IP}:{SERVER_PORT}"

SCREEN_PORT = int(os.getenv("SCREEN_PORT", "5001"))