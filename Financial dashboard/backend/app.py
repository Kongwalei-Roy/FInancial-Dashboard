from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_socketio import SocketIO, emit
import sqlite3
import json
from datetime import datetime
from config import Config
from data_fetcher import DataFetcher
from alert_engine import AlertEngine

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key'
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")

# Initialize components
data_fetcher = DataFetcher(alpha_vantage_key=Config.ALPHA_VANTAGE_KEY)
alert_engine = AlertEngine(
    db_path='alerts.db',
    twilio_sid=Config.TWILIO_SID,
    twilio_token=Config.TWILIO_TOKEN,
    twilio_phone=Config.TWILIO_PHONE,
    sendgrid_key=Config.SENDGRID_API_KEY,
    from_email=Config.FROM_EMAIL
)

# Database setup
def init_db():
    conn = sqlite3.connect('alerts.db')
    cursor = conn.cursor()
    
    # Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Alerts table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            symbol TEXT NOT NULL,
            alert_type TEXT NOT NULL,
            threshold REAL NOT NULL,
            condition TEXT NOT NULL,
            notification_method TEXT NOT NULL,
            contact TEXT NOT NULL,
            active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_triggered TIMESTAMP,
            triggered_count INTEGER DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # Watchlists table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS watchlists (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            symbols TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    conn.commit()
    conn.close()

init_db()

# Routes
@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'healthy', 'timestamp': datetime.now().isoformat()})

@app.route('/api/price/<symbol>', methods=['GET'])
def get_price(symbol):
    data = data_fetcher.get_stock_price(symbol.upper())
    if data:
        return jsonify(data)
    return jsonify({'error': 'Symbol not found'}), 404

@app.route('/api/prices', methods=['POST'])
def get_multiple_prices():
    symbols = request.json.get('symbols', [])
    data = data_fetcher.get_multiple_prices(symbols)
    return jsonify(data)

@app.route('/api/historical/<symbol>', methods=['GET'])
def get_historical(symbol):
    period = request.args.get('period', '1mo')
    data = data_fetcher.get_historical_data(symbol.upper(), period)
    if data:
        return jsonify(data)
    return jsonify({'error': 'Data not found'}), 404

@app.route('/api/alerts', methods=['POST'])
def create_alert():
    data = request.json
    
    required_fields = ['user_id', 'symbol', 'alert_type', 'threshold', 'condition', 'notification_method', 'contact']
    for field in required_fields:
        if field not in data:
            return jsonify({'error': f'Missing field: {field}'}), 400
    
    conn = sqlite3.connect('alerts.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO alerts (user_id, symbol, alert_type, threshold, condition, notification_method, contact)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (data['user_id'], data['symbol'].upper(), data['alert_type'], 
          data['threshold'], data['condition'], data['notification_method'], data['contact']))
    
    alert_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    return jsonify({'id': alert_id, 'message': 'Alert created successfully'})

@app.route('/api/alerts/<int:user_id>', methods=['GET'])
def get_user_alerts(user_id):
    conn = sqlite3.connect('alerts.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT id, symbol, alert_type, threshold, condition, notification_method, 
               contact, active, created_at, last_triggered, triggered_count
        FROM alerts WHERE user_id = ?
        ORDER BY created_at DESC
    ''', (user_id,))
    
    alerts = []
    for row in cursor.fetchall():
        alerts.append({
            'id': row[0],
            'symbol': row[1],
            'alert_type': row[2],
            'threshold': row[3],
            'condition': row[4],
            'notification_method': row[5],
            'contact': row[6],
            'active': bool(row[7]),
            'created_at': row[8],
            'last_triggered': row[9],
            'triggered_count': row[10]
        })
    
    conn.close()
    return jsonify(alerts)

@app.route('/api/alerts/<int:alert_id>', methods=['PUT'])
def update_alert(alert_id):
    data = request.json
    
    conn = sqlite3.connect('alerts.db')
    cursor = conn.cursor()
    
    updates = []
    values = []
    
    if 'threshold' in data:
        updates.append('threshold = ?')
        values.append(data['threshold'])
    if 'condition' in data:
        updates.append('condition = ?')
        values.append(data['condition'])
    if 'active' in data:
        updates.append('active = ?')
        values.append(int(data['active']))
    
    if updates:
        values.append(alert_id)
        cursor.execute(f'''
            UPDATE alerts SET {', '.join(updates)} WHERE id = ?
        ''', values)
        conn.commit()
    
    conn.close()
    return jsonify({'message': 'Alert updated successfully'})

@app.route('/api/alerts/<int:alert_id>', methods=['DELETE'])
def delete_alert(alert_id):
    conn = sqlite3.connect('alerts.db')
    cursor = conn.cursor()
    
    cursor.execute('DELETE FROM alerts WHERE id = ?', (alert_id,))
    conn.commit()
    conn.close()
    
    return jsonify({'message': 'Alert deleted successfully'})

@app.route('/api/watchlist', methods=['POST'])
def create_watchlist():
    data = request.json
    
    conn = sqlite3.connect('alerts.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO watchlists (user_id, name, symbols)
        VALUES (?, ?, ?)
    ''', (data['user_id'], data['name'], json.dumps(data['symbols'])))
    
    watchlist_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    return jsonify({'id': watchlist_id, 'message': 'Watchlist created successfully'})

@app.route('/api/watchlist/<int:user_id>', methods=['GET'])
def get_watchlists(user_id):
    conn = sqlite3.connect('alerts.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT id, name, symbols FROM watchlists WHERE user_id = ?', (user_id,))
    
    watchlists = []
    for row in cursor.fetchall():
        watchlists.append({
            'id': row[0],
            'name': row[1],
            'symbols': json.loads(row[2])
        })
    
    conn.close()
    return jsonify(watchlists)

# WebSocket events for real-time updates
@socketio.on('connect')
def handle_connect():
    print('Client connected')
    emit('connected', {'message': 'Connected to financial alert system'})

@socketio.on('subscribe')
def handle_subscribe(data):
    symbols = data.get('symbols', [])
    for symbol in symbols:
        socketio.start_background_task(send_price_updates, symbol)

def send_price_updates(symbol):
    while True:
        data = data_fetcher.get_stock_price(symbol)
        if data:
            socketio.emit('price_update', data)
        socketio.sleep(30)  # Update every 30 seconds

# Start alert monitoring
alert_engine.start_monitoring(data_fetcher, interval=Config.CHECK_INTERVAL)

if __name__ == '__main__':
    socketio.run(app, debug=True, port=5000)