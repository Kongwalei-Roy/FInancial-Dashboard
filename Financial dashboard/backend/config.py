import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Database
    DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///alerts.db')
    
    # API Keys
    ALPHA_VANTAGE_KEY = os.getenv('ALPHA_VANTAGE_KEY', 'demo')
    TWILIO_SID = os.getenv('TWILIO_SID', '')
    TWILIO_TOKEN = os.getenv('TWILIO_TOKEN', '')
    TWILIO_PHONE = os.getenv('TWILIO_PHONE', '')
    
    # Email (SendGrid)
    SENDGRID_API_KEY = os.getenv('SENDGRID_API_KEY', '')
    FROM_EMAIL = os.getenv('FROM_EMAIL', 'alerts@yourdomain.com')
    
    # Alert Settings
    CHECK_INTERVAL = 60  # seconds
    MAX_ALERTS_PER_USER = 50