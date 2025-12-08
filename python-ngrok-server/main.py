from flask import Flask
from pyngrok import ngrok

app = Flask(__name__)

# Configuration settings
ngrok_auth_token = "YOUR_NGROK_AUTH_TOKEN"  # Replace with your ngrok auth token
ngrok.set_auth_token(ngrok_auth_token)

@app.route('/')
def home():
    return "Hello, this is a Flask server exposed via ngrok!"

if __name__ == '__main__':
    # Start ngrok tunnel
    public_url = ngrok.connect(5000)
    print(f" * ngrok tunnel \"{public_url}\" -> \"http://127.0.0.1:5000\"")
    
    # Start the Flask server
    app.run(port=5000)