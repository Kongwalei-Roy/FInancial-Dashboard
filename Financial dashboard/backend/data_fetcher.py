import yfinance as yf
import requests
import pandas as pd
from datetime import datetime, timedelta
import time

class DataFetcher:
    def __init__(self, alpha_vantage_key=None):
        self.alpha_vantage_key = alpha_vantage_key
        self.cache = {}
        self.cache_duration = 300  # 5 minutes
    
    def get_stock_price(self, symbol):
        """Get current stock price"""
        try:
            # Check cache
            if symbol in self.cache:
                cached_data, timestamp = self.cache[symbol]
                if time.time() - timestamp < self.cache_duration:
                    return cached_data
            
            # Fetch from Yahoo Finance
            stock = yf.Ticker(symbol)
            data = stock.history(period="1d", interval="1m")
            
            if not data.empty:
                current_price = data['Close'].iloc[-1]
                change = ((current_price - data['Open'].iloc[0]) / data['Open'].iloc[0]) * 100
                
                result = {
                    'symbol': symbol,
                    'price': round(current_price, 2),
                    'change': round(change, 2),
                    'volume': int(data['Volume'].iloc[-1]),
                    'timestamp': datetime.now().isoformat()
                }
                
                # Update cache
                self.cache[symbol] = (result, time.time())
                return result
            return None
            
        except Exception as e:
            print(f"Error fetching {symbol}: {e}")
            return None
    
    def get_historical_data(self, symbol, period='1mo'):
        """Get historical data"""
        try:
            stock = yf.Ticker(symbol)
            hist = stock.history(period=period)
            
            if not hist.empty:
                return hist.reset_index().to_dict('records')
            return None
            
        except Exception as e:
            print(f"Error fetching historical data: {e}")
            return None
    
    def get_crypto_price(self, symbol):
        """Get cryptocurrency price"""
        try:
            # Use CoinGecko API
            url = f"https://api.coingecko.com/api/v3/simple/price?ids={symbol}&vs_currencies=usd&include_24hr_change=true"
            response = requests.get(url)
            data = response.json()
            
            if symbol in data:
                return {
                    'symbol': symbol.upper(),
                    'price': data[symbol]['usd'],
                    'change': data[symbol]['usd_24h_change'],
                    'timestamp': datetime.now().isoformat()
                }
            return None
            
        except Exception as e:
            print(f"Error fetching crypto: {e}")
            return None
    
    def get_multiple_prices(self, symbols):
        """Get prices for multiple symbols"""
        results = {}
        for symbol in symbols:
            price_data = self.get_stock_price(symbol)
            if price_data:
                results[symbol] = price_data
            time.sleep(0.1)  # Rate limiting
        return results