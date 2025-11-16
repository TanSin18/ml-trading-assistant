"""
Data collection system for market data, options chains, and technical indicators.
Uses yfinance (primary) and Alpha Vantage (backup) for data fetching.
"""

import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import sqlite3
from pathlib import Path
import requests
import time

from trading_system.config import config


class DataCollector:
    """Collects and processes market data"""

    def __init__(self):
        self.db_path = config.database_path
        self.alpha_vantage_key = config.api.alpha_vantage_key
        self._init_database()

    def _init_database(self):
        """Initialize market data database tables"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS market_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date DATE NOT NULL,
                ticker VARCHAR(10) NOT NULL,
                open REAL,
                high REAL,
                low REAL,
                close REAL,
                volume INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(date, ticker)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS technical_indicators (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date DATE NOT NULL,
                ticker VARCHAR(10) NOT NULL,
                rsi_14 REAL,
                macd REAL,
                macd_signal REAL,
                bb_upper REAL,
                bb_middle REAL,
                bb_lower REAL,
                bb_width REAL,
                atr_14 REAL,
                ma_20 REAL,
                ma_50 REAL,
                ma_200 REAL,
                volume_ratio REAL,
                volatility_20 REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(date, ticker)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS options_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date DATE NOT NULL,
                ticker VARCHAR(10) NOT NULL,
                expiration DATE NOT NULL,
                strike REAL NOT NULL,
                option_type VARCHAR(4) NOT NULL,
                bid REAL,
                ask REAL,
                last_price REAL,
                volume INTEGER,
                open_interest INTEGER,
                implied_volatility REAL,
                delta REAL,
                gamma REAL,
                theta REAL,
                vega REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(date, ticker, expiration, strike, option_type)
            )
        """)

        conn.commit()
        conn.close()

    def fetch_price_data(self, ticker: str, days: int = 252) -> pd.DataFrame:
        """
        Fetch historical price data for a ticker

        Args:
            ticker: Stock ticker symbol
            days: Number of days of historical data

        Returns:
            DataFrame with OHLCV data
        """
        try:
            stock = yf.Ticker(ticker)
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)

            df = stock.history(start=start_date, end=end_date)

            if df.empty:
                raise ValueError(f"No data returned for {ticker}")

            df.index = pd.to_datetime(df.index).date
            df = df.rename(columns={
                'Open': 'open',
                'High': 'high',
                'Low': 'low',
                'Close': 'close',
                'Volume': 'volume'
            })

            return df[['open', 'high', 'low', 'close', 'volume']]

        except Exception as e:
            print(f"❌ Error fetching price data for {ticker}: {e}")
            return pd.DataFrame()

    def fetch_options_chain(self, ticker: str, expiration: Optional[str] = None) -> pd.DataFrame:
        """
        Fetch options chain data

        Args:
            ticker: Stock ticker symbol
            expiration: Specific expiration date (YYYY-MM-DD) or None for all

        Returns:
            DataFrame with options data
        """
        try:
            stock = yf.Ticker(ticker)

            if expiration:
                options = stock.option_chain(expiration)
            else:
                # Get nearest expiration
                expirations = stock.options
                if not expirations:
                    return pd.DataFrame()
                expiration = expirations[0]
                options = stock.option_chain(expiration)

            # Process calls
            calls = options.calls.copy()
            calls['option_type'] = 'CALL'
            calls['expiration'] = expiration

            # Process puts
            puts = options.puts.copy()
            puts['option_type'] = 'PUT'
            puts['expiration'] = expiration

            # Combine
            df = pd.concat([calls, puts], ignore_index=True)

            # Rename columns to match our schema
            column_mapping = {
                'strike': 'strike',
                'bid': 'bid',
                'ask': 'ask',
                'lastPrice': 'last_price',
                'volume': 'volume',
                'openInterest': 'open_interest',
                'impliedVolatility': 'implied_volatility'
            }

            df = df.rename(columns=column_mapping)
            df['ticker'] = ticker
            df['date'] = datetime.now().date()

            # Select relevant columns
            columns = ['date', 'ticker', 'expiration', 'strike', 'option_type',
                      'bid', 'ask', 'last_price', 'volume', 'open_interest',
                      'implied_volatility']

            # Add Greeks if available
            for greek in ['delta', 'gamma', 'theta', 'vega']:
                if greek in df.columns:
                    columns.append(greek)
                else:
                    df[greek] = None

            return df[columns]

        except Exception as e:
            print(f"❌ Error fetching options for {ticker}: {e}")
            return pd.DataFrame()

    def calculate_technical_indicators(self, df: pd.DataFrame) -> Dict[str, float]:
        """
        Calculate technical indicators from price data

        Args:
            df: DataFrame with OHLCV data

        Returns:
            Dictionary of indicator values
        """
        if df.empty or len(df) < 50:
            return {}

        indicators = {}

        try:
            # RSI (14-day)
            delta = df['close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
            rs = gain / loss
            indicators['rsi_14'] = float(100 - (100 / (1 + rs.iloc[-1])))

            # MACD
            exp1 = df['close'].ewm(span=12, adjust=False).mean()
            exp2 = df['close'].ewm(span=26, adjust=False).mean()
            macd = exp1 - exp2
            signal = macd.ewm(span=9, adjust=False).mean()
            indicators['macd'] = float(macd.iloc[-1])
            indicators['macd_signal'] = float(signal.iloc[-1])

            # Bollinger Bands
            ma20 = df['close'].rolling(window=20).mean()
            std20 = df['close'].rolling(window=20).std()
            indicators['bb_upper'] = float(ma20.iloc[-1] + (std20.iloc[-1] * 2))
            indicators['bb_middle'] = float(ma20.iloc[-1])
            indicators['bb_lower'] = float(ma20.iloc[-1] - (std20.iloc[-1] * 2))
            indicators['bb_width'] = float(std20.iloc[-1] * 4)

            # ATR (14-day)
            high_low = df['high'] - df['low']
            high_close = np.abs(df['high'] - df['close'].shift())
            low_close = np.abs(df['low'] - df['close'].shift())
            ranges = pd.concat([high_low, high_close, low_close], axis=1)
            true_range = ranges.max(axis=1)
            indicators['atr_14'] = float(true_range.rolling(14).mean().iloc[-1])

            # Moving Averages
            indicators['ma_20'] = float(df['close'].rolling(window=20).mean().iloc[-1])
            indicators['ma_50'] = float(df['close'].rolling(window=50).mean().iloc[-1])
            if len(df) >= 200:
                indicators['ma_200'] = float(df['close'].rolling(window=200).mean().iloc[-1])

            # Volume Ratio (current vs 20-day average)
            avg_volume = df['volume'].rolling(window=20).mean().iloc[-1]
            indicators['volume_ratio'] = float(df['volume'].iloc[-1] / avg_volume) if avg_volume > 0 else 1.0

            # Volatility (20-day)
            returns = df['close'].pct_change()
            indicators['volatility_20'] = float(returns.rolling(window=20).std() * np.sqrt(252) * 100)

        except Exception as e:
            print(f"⚠️  Error calculating indicators: {e}")

        return indicators

    def save_market_data(self, ticker: str, df: pd.DataFrame):
        """Save market data to database"""
        if df.empty:
            return

        conn = sqlite3.connect(self.db_path)

        for date, row in df.iterrows():
            try:
                conn.execute("""
                    INSERT OR REPLACE INTO market_data
                    (date, ticker, open, high, low, close, volume)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (date, ticker, row['open'], row['high'], row['low'],
                     row['close'], row['volume']))
            except Exception as e:
                print(f"⚠️  Error saving market data for {date}: {e}")

        conn.commit()
        conn.close()

    def save_technical_indicators(self, ticker: str, date: datetime.date, indicators: Dict[str, float]):
        """Save technical indicators to database"""
        if not indicators:
            return

        conn = sqlite3.connect(self.db_path)

        try:
            conn.execute("""
                INSERT OR REPLACE INTO technical_indicators
                (date, ticker, rsi_14, macd, macd_signal, bb_upper, bb_middle, bb_lower,
                 bb_width, atr_14, ma_20, ma_50, ma_200, volume_ratio, volatility_20)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                date, ticker,
                indicators.get('rsi_14'),
                indicators.get('macd'),
                indicators.get('macd_signal'),
                indicators.get('bb_upper'),
                indicators.get('bb_middle'),
                indicators.get('bb_lower'),
                indicators.get('bb_width'),
                indicators.get('atr_14'),
                indicators.get('ma_20'),
                indicators.get('ma_50'),
                indicators.get('ma_200'),
                indicators.get('volume_ratio'),
                indicators.get('volatility_20')
            ))
            conn.commit()
        except Exception as e:
            print(f"⚠️  Error saving indicators: {e}")
        finally:
            conn.close()

    def save_options_data(self, df: pd.DataFrame):
        """Save options chain data to database"""
        if df.empty:
            return

        conn = sqlite3.connect(self.db_path)

        for _, row in df.iterrows():
            try:
                conn.execute("""
                    INSERT OR REPLACE INTO options_data
                    (date, ticker, expiration, strike, option_type, bid, ask, last_price,
                     volume, open_interest, implied_volatility, delta, gamma, theta, vega)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    row['date'], row['ticker'], row['expiration'], row['strike'],
                    row['option_type'], row['bid'], row['ask'], row['last_price'],
                    row['volume'], row['open_interest'], row['implied_volatility'],
                    row.get('delta'), row.get('gamma'), row.get('theta'), row.get('vega')
                ))
            except Exception as e:
                print(f"⚠️  Error saving options data: {e}")

        conn.commit()
        conn.close()

    def get_market_snapshot(self, ticker: str) -> Dict[str, any]:
        """
        Get current market snapshot with all relevant data

        Returns comprehensive market data for analysis
        """
        print(f"📊 Fetching market snapshot for {ticker}...")

        # Fetch price data
        df = self.fetch_price_data(ticker, days=252)
        if df.empty:
            return {}

        # Save to database
        self.save_market_data(ticker, df)

        # Calculate indicators
        indicators = self.calculate_technical_indicators(df)
        today = datetime.now().date()
        self.save_technical_indicators(ticker, today, indicators)

        # Get current price info
        current_price = df['close'].iloc[-1]
        prev_close = df['close'].iloc[-2] if len(df) > 1 else current_price
        price_change = ((current_price - prev_close) / prev_close) * 100

        # Compile snapshot
        snapshot = {
            'ticker': ticker,
            'date': today,
            'price': current_price,
            'price_change': price_change,
            'volume': df['volume'].iloc[-1],
            'indicators': indicators,
            'price_data': df.tail(60)  # Last 60 days for context
        }

        return snapshot

    def collect_daily_data(self) -> Dict[str, any]:
        """
        Collect all data needed for daily trading decisions

        This is the main function called each morning
        """
        print("🔄 Starting daily data collection...")

        data = {
            'timestamp': datetime.now(),
            'tickers': {}
        }

        # Collect data for each ticker
        for ticker in config.trading.preferred_tickers + ['VIX']:
            snapshot = self.get_market_snapshot(ticker)
            if snapshot:
                data['tickers'][ticker] = snapshot

        # Add VIX-specific data
        if 'VIX' in data['tickers']:
            vix_price = data['tickers']['VIX']['price']
            vix_change = data['tickers']['VIX']['price_change']

            # Classify volatility regime
            if vix_price < config.strategy.vix_low_threshold:
                vol_regime = "LOW_VOL"
            elif vix_price < config.strategy.vix_high_threshold:
                vol_regime = "NORMAL_VOL"
            elif vix_price < config.strategy.vix_extreme_threshold:
                vol_regime = "HIGH_VOL"
            else:
                vol_regime = "EXTREME_VOL"

            data['volatility_regime'] = vol_regime
            data['vix_level'] = vix_price
            data['vix_change'] = vix_change

        print(f"✅ Data collection complete: {len(data['tickers'])} tickers")
        return data


if __name__ == "__main__":
    # Test data collection
    collector = DataCollector()

    print("\n🧪 Testing Data Collector\n")

    # Test price data
    print("1. Fetching SPY price data...")
    spy_data = collector.fetch_price_data("SPY", days=60)
    print(f"   Retrieved {len(spy_data)} days of data")
    print(f"   Latest close: ${spy_data['close'].iloc[-1]:.2f}")

    # Test indicators
    print("\n2. Calculating technical indicators...")
    indicators = collector.calculate_technical_indicators(spy_data)
    for name, value in indicators.items():
        print(f"   {name}: {value:.2f}")

    # Test market snapshot
    print("\n3. Getting market snapshot...")
    snapshot = collector.get_market_snapshot("SPY")
    print(f"   Price: ${snapshot['price']:.2f}")
    print(f"   Change: {snapshot['price_change']:+.2f}%")
    print(f"   RSI: {snapshot['indicators'].get('rsi_14', 0):.2f}")

    print("\n✅ Data collector tests complete!")
