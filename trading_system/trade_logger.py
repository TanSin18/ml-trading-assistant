"""
Trade logging and database management system.
Tracks all trades, positions, and performance metrics.
"""

import sqlite3
from typing import Dict, List, Optional, Tuple
from datetime import datetime, date, timedelta
from dataclasses import dataclass, asdict
import pandas as pd
import json

from trading_system.config import config


@dataclass
class Trade:
    """Trade record"""
    # Entry data
    entry_date: date
    ticker: str
    strategy: str  # cash_secured_put, iron_condor, call_spread
    option_type: str  # PUT, CALL
    strike: float
    strike2: Optional[float]  # For spreads
    expiration: date
    contracts: int
    premium: float  # Total premium collected
    underlying_price_entry: float

    # Market conditions at entry
    vix_entry: float
    regime_entry: str
    rsi_entry: Optional[float]

    # ML prediction (if available)
    ml_prediction: Optional[float]
    ml_confidence: Optional[float]

    # Exit data (filled when trade closed)
    exit_date: Optional[date] = None
    exit_price: Optional[float] = None
    profit_loss: Optional[float] = None
    outcome: Optional[str] = None  # WIN, LOSS, BREAK_EVEN
    days_held: Optional[int] = None
    return_pct: Optional[float] = None

    # Additional metadata
    notes: Optional[str] = None
    trade_id: Optional[int] = None


@dataclass
class Position:
    """Open position (extends Trade)"""
    trade_id: int
    current_option_price: float
    current_underlying_price: float
    current_pnl: float
    days_to_expiration: int
    days_held: int
    unrealized_pnl_pct: float


class TradeLogger:
    """Manages trade database and performance tracking"""

    def __init__(self):
        self.db_path = config.database_path
        self._init_database()

    def _init_database(self):
        """Initialize all database tables"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Trades table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trades (
                trade_id INTEGER PRIMARY KEY AUTOINCREMENT,
                entry_date DATE NOT NULL,
                ticker VARCHAR(10) NOT NULL,
                strategy VARCHAR(50) NOT NULL,
                option_type VARCHAR(10) NOT NULL,
                strike REAL NOT NULL,
                strike2 REAL,
                expiration DATE NOT NULL,
                contracts INTEGER NOT NULL,
                premium REAL NOT NULL,
                underlying_price_entry REAL NOT NULL,
                vix_entry REAL,
                regime_entry VARCHAR(50),
                rsi_entry REAL,
                ml_prediction REAL,
                ml_confidence REAL,
                exit_date DATE,
                exit_price REAL,
                profit_loss REAL,
                outcome VARCHAR(20),
                days_held INTEGER,
                return_pct REAL,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Daily performance metrics
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS daily_performance (
                date DATE PRIMARY KEY,
                trades_opened INTEGER DEFAULT 0,
                trades_closed INTEGER DEFAULT 0,
                daily_pnl REAL DEFAULT 0,
                cumulative_pnl REAL DEFAULT 0,
                win_count INTEGER DEFAULT 0,
                loss_count INTEGER DEFAULT 0,
                win_rate REAL,
                open_positions INTEGER DEFAULT 0,
                capital_deployed REAL DEFAULT 0,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Claude analyses storage
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS claude_analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date DATE NOT NULL,
                analysis_type VARCHAR(50) NOT NULL,
                regime VARCHAR(50),
                confidence REAL,
                recommendations TEXT,
                full_response TEXT,
                tokens_used INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # ML predictions vs actuals
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ml_predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trade_id INTEGER,
                prediction_date DATE NOT NULL,
                predicted_outcome REAL,
                predicted_probability REAL,
                actual_outcome REAL,
                features TEXT,
                model_version VARCHAR(50),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (trade_id) REFERENCES trades(trade_id)
            )
        """)

        # Weekly statistics
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS weekly_stats (
                week_start DATE PRIMARY KEY,
                week_end DATE,
                total_trades INTEGER,
                win_count INTEGER,
                loss_count INTEGER,
                win_rate REAL,
                total_pnl REAL,
                avg_win REAL,
                avg_loss REAL,
                sharpe_ratio REAL,
                max_drawdown REAL,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()
        conn.close()

    def log_trade_entry(self, trade: Trade) -> int:
        """
        Log a new trade entry

        Returns: trade_id
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO trades (
                entry_date, ticker, strategy, option_type, strike, strike2,
                expiration, contracts, premium, underlying_price_entry,
                vix_entry, regime_entry, rsi_entry, ml_prediction, ml_confidence,
                notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            trade.entry_date,
            trade.ticker,
            trade.strategy,
            trade.option_type,
            trade.strike,
            trade.strike2,
            trade.expiration,
            trade.contracts,
            trade.premium,
            trade.underlying_price_entry,
            trade.vix_entry,
            trade.regime_entry,
            trade.rsi_entry,
            trade.ml_prediction,
            trade.ml_confidence,
            trade.notes
        ))

        trade_id = cursor.lastrowid
        conn.commit()
        conn.close()

        # Update daily performance
        self._update_daily_performance(trade.entry_date, trades_opened=1)

        print(f"✅ Trade logged: ID {trade_id} - {trade.ticker} {trade.strategy}")
        return trade_id

    def log_trade_exit(self, trade_id: int, exit_date: date, exit_price: float, notes: str = None):
        """
        Log trade exit and calculate P&L

        Args:
            trade_id: Trade ID to close
            exit_date: Exit date
            exit_price: Exit price of option
            notes: Optional notes
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Get trade details
        cursor.execute("""
            SELECT entry_date, premium, contracts, expiration
            FROM trades WHERE trade_id = ?
        """, (trade_id,))

        result = cursor.fetchone()
        if not result:
            print(f"❌ Trade {trade_id} not found")
            conn.close()
            return

        entry_date, premium, contracts, expiration = result
        entry_date = datetime.strptime(entry_date, '%Y-%m-%d').date()
        expiration = datetime.strptime(expiration, '%Y-%m-%d').date()

        # Calculate P&L
        # For short options: profit = premium collected - exit price
        profit_loss = premium - (exit_price * 100 * contracts)
        days_held = (exit_date - entry_date).days
        return_pct = (profit_loss / premium * 100) if premium > 0 else 0

        # Determine outcome
        if profit_loss > premium * 0.1:  # >10% profit
            outcome = "WIN"
        elif profit_loss < -premium * 0.1:  # >10% loss
            outcome = "LOSS"
        else:
            outcome = "BREAK_EVEN"

        # Update trade
        cursor.execute("""
            UPDATE trades SET
                exit_date = ?,
                exit_price = ?,
                profit_loss = ?,
                outcome = ?,
                days_held = ?,
                return_pct = ?,
                notes = COALESCE(notes || '; ', '') || ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE trade_id = ?
        """, (
            exit_date,
            exit_price,
            profit_loss,
            outcome,
            days_held,
            return_pct,
            notes or '',
            trade_id
        ))

        conn.commit()
        conn.close()

        # Update daily performance
        win_count = 1 if outcome == "WIN" else 0
        loss_count = 1 if outcome == "LOSS" else 0
        self._update_daily_performance(
            exit_date,
            trades_closed=1,
            daily_pnl=profit_loss,
            win_count=win_count,
            loss_count=loss_count
        )

        print(f"✅ Trade {trade_id} closed: {outcome} ${profit_loss:+.2f} ({return_pct:+.1f}%)")

    def get_open_positions(self) -> List[Dict]:
        """Get all open positions with current status"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT trade_id, entry_date, ticker, strategy, option_type,
                   strike, strike2, expiration, contracts, premium,
                   underlying_price_entry, regime_entry
            FROM trades
            WHERE exit_date IS NULL
            ORDER BY entry_date DESC
        """)

        positions = []
        for row in cursor.fetchall():
            trade_id, entry_date, ticker, strategy, option_type, strike, strike2, \
            expiration, contracts, premium, underlying_entry, regime = row

            entry_date = datetime.strptime(entry_date, '%Y-%m-%d').date()
            expiration = datetime.strptime(expiration, '%Y-%m-%d').date()

            days_held = (date.today() - entry_date).days
            days_to_exp = (expiration - date.today()).days

            positions.append({
                'trade_id': trade_id,
                'ticker': ticker,
                'strategy': strategy,
                'option_type': option_type,
                'strike': strike,
                'strike2': strike2,
                'expiration': expiration,
                'contracts': contracts,
                'premium': premium,
                'underlying_price_entry': underlying_entry,
                'regime_entry': regime,
                'days_held': days_held,
                'days_to_expiration': days_to_exp,
                'entry_date': entry_date
            })

        conn.close()
        return positions

    def get_trade_history(self, days: int = 30) -> pd.DataFrame:
        """Get trade history as DataFrame"""
        conn = sqlite3.connect(self.db_path)

        query = """
            SELECT trade_id, entry_date, exit_date, ticker, strategy,
                   strike, expiration, contracts, premium, profit_loss,
                   outcome, days_held, return_pct, regime_entry
            FROM trades
            WHERE entry_date >= date('now', '-{} days')
            ORDER BY entry_date DESC
        """.format(days)

        df = pd.read_sql_query(query, conn)
        conn.close()

        return df

    def get_performance_metrics(self, days: int = 30) -> Dict:
        """Calculate performance metrics"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Get closed trades in period
        cursor.execute("""
            SELECT COUNT(*) as total_trades,
                   SUM(CASE WHEN outcome = 'WIN' THEN 1 ELSE 0 END) as wins,
                   SUM(CASE WHEN outcome = 'LOSS' THEN 1 ELSE 0 END) as losses,
                   SUM(profit_loss) as total_pnl,
                   AVG(CASE WHEN outcome = 'WIN' THEN profit_loss END) as avg_win,
                   AVG(CASE WHEN outcome = 'LOSS' THEN profit_loss END) as avg_loss,
                   AVG(return_pct) as avg_return_pct
            FROM trades
            WHERE exit_date IS NOT NULL
              AND exit_date >= date('now', '-{} days')
        """.format(days))

        result = cursor.fetchone()

        total_trades = result[0] or 0
        wins = result[1] or 0
        losses = result[2] or 0
        total_pnl = result[3] or 0
        avg_win = result[4] or 0
        avg_loss = result[5] or 0
        avg_return_pct = result[6] or 0

        win_rate = (wins / total_trades * 100) if total_trades > 0 else 0

        # Get daily P&L for metrics
        cursor.execute("""
            SELECT daily_pnl
            FROM daily_performance
            WHERE date >= date('now', '-{} days')
            ORDER BY date
        """.format(days))

        daily_pnls = [row[0] for row in cursor.fetchall() if row[0]]

        # Calculate Sharpe ratio (simplified)
        if daily_pnls and len(daily_pnls) > 1:
            returns = pd.Series(daily_pnls)
            sharpe = (returns.mean() / returns.std() * (252 ** 0.5)) if returns.std() > 0 else 0
        else:
            sharpe = 0

        # Max drawdown
        if daily_pnls:
            cumulative = pd.Series(daily_pnls).cumsum()
            running_max = cumulative.cummax()
            drawdown = cumulative - running_max
            max_drawdown = drawdown.min()
        else:
            max_drawdown = 0

        conn.close()

        return {
            'total_trades': total_trades,
            'wins': wins,
            'losses': losses,
            'win_rate': win_rate,
            'total_pnl': total_pnl,
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'avg_return_pct': avg_return_pct,
            'sharpe_ratio': sharpe,
            'max_drawdown': max_drawdown,
            'profit_factor': abs(avg_win / avg_loss) if avg_loss != 0 else 0
        }

    def save_claude_analysis(self, analysis_date: date, analysis_type: str,
                            regime: str, confidence: float,
                            recommendations: List[Dict], full_response: str,
                            tokens_used: int = 0):
        """Save Claude analysis to database"""
        conn = sqlite3.connect(self.db_path)

        conn.execute("""
            INSERT INTO claude_analyses
            (date, analysis_type, regime, confidence, recommendations, full_response, tokens_used)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            analysis_date,
            analysis_type,
            regime,
            confidence,
            json.dumps(recommendations),
            full_response,
            tokens_used
        ))

        conn.commit()
        conn.close()

    def save_ml_prediction(self, trade_id: int, predicted_outcome: float,
                          predicted_probability: float, features: Dict,
                          model_version: str):
        """Save ML model prediction"""
        conn = sqlite3.connect(self.db_path)

        conn.execute("""
            INSERT INTO ml_predictions
            (trade_id, prediction_date, predicted_outcome, predicted_probability,
             features, model_version)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            trade_id,
            date.today(),
            predicted_outcome,
            predicted_probability,
            json.dumps(features),
            model_version
        ))

        conn.commit()
        conn.close()

    def _update_daily_performance(self, date: date, trades_opened: int = 0,
                                  trades_closed: int = 0, daily_pnl: float = 0,
                                  win_count: int = 0, loss_count: int = 0):
        """Update daily performance metrics"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Get current values
        cursor.execute("""
            SELECT trades_opened, trades_closed, daily_pnl, win_count, loss_count
            FROM daily_performance WHERE date = ?
        """, (date,))

        result = cursor.fetchone()

        if result:
            # Update existing
            new_opened = result[0] + trades_opened
            new_closed = result[1] + trades_closed
            new_pnl = result[2] + daily_pnl
            new_wins = result[3] + win_count
            new_losses = result[4] + loss_count

            new_win_rate = (new_wins / new_closed * 100) if new_closed > 0 else 0

            cursor.execute("""
                UPDATE daily_performance SET
                    trades_opened = ?,
                    trades_closed = ?,
                    daily_pnl = ?,
                    win_count = ?,
                    loss_count = ?,
                    win_rate = ?
                WHERE date = ?
            """, (new_opened, new_closed, new_pnl, new_wins, new_losses, new_win_rate, date))
        else:
            # Insert new
            win_rate = (win_count / trades_closed * 100) if trades_closed > 0 else 0

            cursor.execute("""
                INSERT INTO daily_performance
                (date, trades_opened, trades_closed, daily_pnl, win_count, loss_count, win_rate)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (date, trades_opened, trades_closed, daily_pnl, win_count, loss_count, win_rate))

        conn.commit()
        conn.close()

    def get_statistics_summary(self) -> str:
        """Get formatted statistics summary"""
        metrics_30d = self.get_performance_metrics(30)
        metrics_7d = self.get_performance_metrics(7)
        open_positions = len(self.get_open_positions())

        summary = f"""
📊 TRADING PERFORMANCE SUMMARY
{'='*50}

LAST 7 DAYS:
  Total Trades: {metrics_7d['total_trades']}
  Win Rate: {metrics_7d['win_rate']:.1f}%
  Total P&L: ${metrics_7d['total_pnl']:+,.2f}
  Avg Win: ${metrics_7d['avg_win']:.2f}
  Avg Loss: ${metrics_7d['avg_loss']:.2f}

LAST 30 DAYS:
  Total Trades: {metrics_30d['total_trades']}
  Win Rate: {metrics_30d['win_rate']:.1f}%
  Total P&L: ${metrics_30d['total_pnl']:+,.2f}
  Sharpe Ratio: {metrics_30d['sharpe_ratio']:.2f}
  Max Drawdown: ${metrics_30d['max_drawdown']:,.2f}
  Profit Factor: {metrics_30d['profit_factor']:.2f}

CURRENT:
  Open Positions: {open_positions}
{'='*50}
"""
        return summary


if __name__ == "__main__":
    # Test trade logger
    print("\n🧪 Testing Trade Logger\n")

    logger = TradeLogger()

    # Create test trade
    test_trade = Trade(
        entry_date=date.today(),
        ticker="SPY",
        strategy="cash_secured_put",
        option_type="PUT",
        strike=450.0,
        strike2=None,
        expiration=date.today() + timedelta(days=7),
        contracts=2,
        premium=250.0,
        underlying_price_entry=455.0,
        vix_entry=13.5,
        regime_entry="BULLISH_TRENDING",
        rsi_entry=58.3,
        ml_prediction=0.75,
        ml_confidence=0.82,
        notes="Test trade"
    )

    # Log entry
    trade_id = logger.log_trade_entry(test_trade)
    print(f"Trade ID: {trade_id}")

    # Get open positions
    positions = logger.get_open_positions()
    print(f"\nOpen Positions: {len(positions)}")
    for pos in positions:
        print(f"  {pos['ticker']} {pos['strategy']} ${pos['strike']}")

    # Get performance metrics
    metrics = logger.get_performance_metrics(30)
    print(f"\nPerformance Metrics:")
    print(f"  Total Trades: {metrics['total_trades']}")
    print(f"  Win Rate: {metrics['win_rate']:.1f}%")

    # Print summary
    print(logger.get_statistics_summary())

    print("\n✅ Trade logger tests complete!")
