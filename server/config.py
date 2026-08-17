"""
Server Configuration
"""

import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Server
    SERVER_IP = os.getenv('SERVER_IP', '192.168.1.100')
    SERVER_PORT = int(os.getenv('SERVER_PORT', 5000))
    SECRET_KEY = os.getenv('SECRET_KEY', 'my-secret-key-12345')
    DEBUG = True
    
    # SQL Server
    SQL_DRIVER = os.getenv('SQL_DRIVER', 'ODBC Driver 17 for SQL Server')
    SQL_SERVER = os.getenv('SQL_SERVER', '172.16.0.92')
    SQL_DATABASE = os.getenv('SQL_DATABASE', 'Remote_Access')
    SQL_USER = os.getenv('SQL_USER', 'sa')
    SQL_PASSWORD = os.getenv('SQL_PASSWORD', 'Win/2020')
    
    @classmethod
    def get_connection_string(cls):
        return (
            f"DRIVER={{{cls.SQL_DRIVER}}};"
            f"SERVER={cls.SQL_SERVER};"
            f"DATABASE={cls.SQL_DATABASE};"
            f"UID={cls.SQL_USER};"
            f"PWD={cls.SQL_PASSWORD};"
        )
    
    # API Keys
    API_KEYS = [
        os.getenv('API_KEY_1', '9fK$2LmP@8xQXvR4tZ6aN$13'),
        os.getenv('API_KEY_2', 'H7k!29Pz$QaT8mLx@R5vY13')
    ]

config = Config()