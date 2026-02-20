import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from twilio.rest import Client
import sqlite3
import json
from datetime import datetime
import threading
import time

class AlertEngine:
    def __init__(self, db_path, twilio_sid=None, twilio_token=None, twilio_phone=None, sendgrid_key=None, from_email=None):
        self.db_path = db_path
        self.twilio_client = Client(twilio_sid, twilio_token) if twilio_sid and twilio_token else None
        self.twilio_phone = twilio_phone
        self.sendgrid_key = sendgrid_key
        self.from_email = from_email
        self.running = False
        self.thread = None
    
    def check_alerts(self, data_fetcher):
        """Check all active alerts"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Get all active alerts
        cursor.execute("""
            SELECT id, user_id, symbol, alert_type, threshold, condition, notification_method, contact
            FROM alerts WHERE active = 1
        """)
        
        alerts = cursor.fetchall()
        
        for alert in alerts:
            alert_id, user_id, symbol, alert_type, threshold, condition, notification_method, contact = alert
            
            # Fetch current data
            if alert_type == 'stock':
                data = data_fetcher.get_stock_price(symbol)
            elif alert_type == 'crypto':
                data = data_fetcher.get_crypto_price(symbol)
            else:
                continue
            
            if data:
                current_value = data['price']
                
                # Check condition
                if self._check_condition(current_value, threshold, condition):
                    # Trigger alert
                    self.send_notification(
                        user_id,
                        notification_method,
                        contact,
                        symbol,
                        current_value,
                        threshold,
                        condition
                    )
                    
                    # Update last triggered
                    cursor.execute("""
                        UPDATE alerts 
                        SET last_triggered = ?, triggered_count = triggered_count + 1
                        WHERE id = ?
                    """, (datetime.now().isoformat(), alert_id))
                    
                    conn.commit()
        
        conn.close()
    
    def _check_condition(self, current, threshold, condition):
        """Check if condition is met"""
        if condition == 'above':
            return current > threshold
        elif condition == 'below':
            return current < threshold
        elif condition == 'equals':
            return abs(current - threshold) < 0.01  # Floating point tolerance
        return False
    
    def send_notification(self, user_id, method, contact, symbol, current_value, threshold, condition):
        """Send notification via specified method"""
        message = f"Alert: {symbol} is {condition} ${threshold}. Current price: ${current_value}"
        
        if method == 'email' and self.sendgrid_key:
            self._send_email(contact, "Financial Alert", message)
        elif method == 'sms' and self.twilio_client:
            self._send_sms(contact, message)
        elif method == 'webhook':
            self._send_webhook(contact, {
                'symbol': symbol,
                'current': current_value,
                'threshold': threshold,
                'condition': condition,
                'message': message
            })
        
        print(f"Notification sent to {user_id} via {method}: {message}")
    
    def _send_email(self, to_email, subject, body):
        """Send email notification"""
        try:
            msg = MIMEMultipart()
            msg['From'] = self.from_email
            msg['To'] = to_email
            msg['Subject'] = subject
            
            msg.attach(MIMEText(body, 'plain'))
            
            # Using SMTP (configure with your email provider)
            server = smtplib.SMTP('smtp.gmail.com', 587)
            server.starttls()
            # Add your email credentials here
            # server.login('your-email@gmail.com', 'password')
            server.send_message(msg)
            server.quit()
            
        except Exception as e:
            print(f"Error sending email: {e}")
    
    def _send_sms(self, to_number, message):
        """Send SMS notification via Twilio"""
        try:
            self.twilio_client.messages.create(
                body=message,
                from_=self.twilio_phone,
                to=to_number
            )
        except Exception as e:
            print(f"Error sending SMS: {e}")
    
    def _send_webhook(self, url, data):
        """Send webhook notification"""
        try:
            import requests
            requests.post(url, json=data)
        except Exception as e:
            print(f"Error sending webhook: {e}")
    
    def start_monitoring(self, data_fetcher, interval=60):
        """Start the alert monitoring thread"""
        self.running = True
        
        def monitor():
            while self.running:
                try:
                    self.check_alerts(data_fetcher)
                except Exception as e:
                    print(f"Error in monitoring loop: {e}")
                time.sleep(interval)
        
        self.thread = threading.Thread(target=monitor)
        self.thread.daemon = True
        self.thread.start()
        print(f"Alert monitoring started (interval: {interval}s)")
    
    def stop_monitoring(self):
        """Stop the monitoring thread"""
        self.running = False
        if self.thread:
            self.thread.join()
        print("Alert monitoring stopped")