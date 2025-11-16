"""
Configuration management for the trading system.
Handles API keys, trading parameters, and strategy settings.
"""

import os
from typing import Dict, Any
from dataclasses import dataclass
from pathlib import Path

# Base directories
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
LOGS_DIR = BASE_DIR / "logs"

# Ensure directories exist
for dir_path in [DATA_DIR, MODELS_DIR, LOGS_DIR]:
    dir_path.mkdir(exist_ok=True)


@dataclass
class APIConfig:
    """API configuration"""
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    alpha_vantage_key: str = os.getenv("ALPHA_VANTAGE_KEY", "")
    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_chat_id: str = os.getenv("TELEGRAM_CHAT_ID", "")

    def validate(self) -> bool:
        """Validate that required API keys are set"""
        if not self.anthropic_api_key:
            print("⚠️  ANTHROPIC_API_KEY not set")
            return False
        return True


@dataclass
class TradingConfig:
    """Trading parameters and risk limits"""
    # Capital management
    total_capital: float = 15000.0  # Total trading capital
    max_capital_per_trade: float = 3000.0  # Max capital per trade (20%)
    max_risk_per_trade: float = 500.0  # Max loss per trade
    max_weekly_loss: float = 1500.0  # Stop trading if weekly loss exceeds

    # Position limits
    max_positions: int = 5  # Maximum concurrent positions
    max_positions_per_ticker: int = 3  # Max positions in same ticker

    # Profit targets
    daily_profit_target: float = 150.0  # Target profit per day
    weekly_profit_target: float = 750.0  # Target profit per week
    profit_take_threshold: float = 0.50  # Close at 50% of max profit
    stop_loss_threshold: float = 2.0  # Close at 2x initial credit (100% loss)

    # Strategy preferences
    preferred_tickers: list = None
    preferred_dte_min: int = 3  # Minimum days to expiration
    preferred_dte_max: int = 7  # Maximum days to expiration

    def __post_init__(self):
        if self.preferred_tickers is None:
            self.preferred_tickers = ["SPY", "QQQ"]


@dataclass
class StrategyConfig:
    """Strategy-specific settings"""

    # Cash-Secured Put settings
    csp_delta_min: float = 0.20
    csp_delta_max: float = 0.30
    csp_min_premium: float = 100.0  # Minimum premium to collect
    csp_max_premium: float = 200.0  # Maximum premium (avoid too risky)
    csp_otm_percent: float = 0.03  # 3-5% out of the money

    # Iron Condor settings
    ic_wing_width: int = 5  # Point spread for wings
    ic_min_premium: float = 50.0
    ic_max_premium: float = 100.0
    ic_delta_short: float = 0.20  # Delta for short strikes

    # Call Spread settings
    cs_delta_short: float = 0.30
    cs_wing_width: int = 5
    cs_min_premium: float = 75.0

    # VIX-based strategy selection
    vix_low_threshold: float = 15.0  # Below = low vol regime
    vix_high_threshold: float = 25.0  # Above = high vol regime
    vix_extreme_threshold: float = 30.0  # Above = stay out


@dataclass
class MLConfig:
    """Machine learning model settings"""
    model_type: str = "xgboost"
    retrain_frequency_days: int = 7  # Retrain weekly
    min_samples_for_training: int = 30  # Min trades before training
    test_size: float = 0.2
    random_state: int = 42

    # Feature engineering
    lookback_periods: list = None
    technical_indicators: list = None

    # Model parameters
    xgb_params: Dict[str, Any] = None

    def __post_init__(self):
        if self.lookback_periods is None:
            self.lookback_periods = [1, 5, 20, 60]  # Days

        if self.technical_indicators is None:
            self.technical_indicators = [
                "rsi_14", "macd", "bb_width", "atr_14",
                "ma_20", "ma_50", "volume_ratio"
            ]

        if self.xgb_params is None:
            self.xgb_params = {
                "objective": "binary:logistic",
                "max_depth": 6,
                "learning_rate": 0.1,
                "n_estimators": 100,
                "subsample": 0.8,
                "colsample_bytree": 0.8,
                "random_state": 42
            }


@dataclass
class NotificationConfig:
    """Notification settings"""
    send_morning_brief: bool = True
    send_trade_alerts: bool = True
    send_position_updates: bool = True
    send_daily_summary: bool = True
    send_weekly_review: bool = True

    morning_brief_time: str = "06:00"  # EST
    trade_scan_time: str = "09:25"  # EST
    daily_summary_time: str = "16:30"  # EST
    weekly_review_day: int = 6  # Sunday = 6


class Config:
    """Main configuration class"""

    def __init__(self):
        self.api = APIConfig()
        self.trading = TradingConfig()
        self.strategy = StrategyConfig()
        self.ml = MLConfig()
        self.notifications = NotificationConfig()

        # Paths
        self.database_path = DATA_DIR / "trading.db"
        self.models_path = MODELS_DIR
        self.logs_path = LOGS_DIR

    def validate(self) -> bool:
        """Validate configuration"""
        return self.api.validate()

    def get_summary(self) -> str:
        """Get configuration summary"""
        return f"""
🔧 Trading System Configuration
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Capital: ${self.trading.total_capital:,.0f}
Max Risk/Trade: ${self.trading.max_risk_per_trade:,.0f}
Max Positions: {self.trading.max_positions}
Daily Target: ${self.trading.daily_profit_target:,.0f}
Weekly Target: ${self.trading.weekly_profit_target:,.0f}

Preferred Tickers: {', '.join(self.trading.preferred_tickers)}
DTE Range: {self.trading.preferred_dte_min}-{self.trading.preferred_dte_max} days

API Keys: {'✅' if self.api.validate() else '❌'}
Database: {self.database_path}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""


# Global config instance
config = Config()


if __name__ == "__main__":
    # Test configuration
    print(config.get_summary())
    print(f"\nValidation: {'✅ PASS' if config.validate() else '❌ FAIL'}")
