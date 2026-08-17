"""
Shared constants
"""

from server.config import config

SERVER_URL = f"http://{config.SERVER_IP}:{config.SERVER_PORT}"
SCREEN_PORT = 5001