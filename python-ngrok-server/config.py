# Contents of /python-ngrok-server/python-ngrok-server/config.py

import os

class Config:
    # Ngrok authentication token
    NGROK_AUTH_TOKEN = os.getenv('NGROK_AUTH_TOKEN', 'your_ngrok_auth_token_here')
    
    # Server settings
    HOST = '0.0.0.0'
    PORT = 5000

    # Additional configuration settings can be added here as needed.