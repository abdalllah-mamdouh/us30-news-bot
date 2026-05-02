import os
from dotenv import load_dotenv
import requests

# تحميل الـ .env
load_dotenv()

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

def send_message(text):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": text,
        "parse_mode": "HTML"
    }
    response = requests.post(url, json=payload)
    return response.json()

# تجربة
if __name__ == "__main__":
    result = send_message("✅ البوت شغال! US30 News Bot جاهز.")
    print(result)