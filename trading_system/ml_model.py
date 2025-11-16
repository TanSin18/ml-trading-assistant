"""
Machine Learning model for trade outcome prediction.
Uses XGBoost to learn from historical trades and market conditions.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from datetime import datetime, date, timedelta
import pickle
from pathlib import Path
import json

try:
    import xgboost as xgb
    from sklearn.model_selection import train_test_split, cross_val_score
    from sklearn.metrics import accuracy_score, classification_report, roc_auc_score
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    print("⚠️  ML libraries not installed. Run: pip install xgboost scikit-learn")

from trading_system.config import config
from trading_system.trade_logger import TradeLogger


class MLModel:
    """Machine learning model for trade prediction"""

    def __init__(self):
        self.model = None
        self.feature_columns = []
        self.model_version = "1.0.0"
        self.model_path = config.models_path / "trade_predictor.pkl"
        self.metadata_path = config.models_path / "model_metadata.json"
        self.logger = TradeLogger()

        # Load model if exists
        if self.model_path.exists():
            self.load_model()

    def engineer_features(self, trade_data: pd.DataFrame,
                         market_data: pd.DataFrame) -> pd.DataFrame:
        """
        Engineer features from trade and market data

        Features include:
        - Market technical indicators
        - Trade characteristics
        - Time-based features
        - Volatility metrics
        """
        features = pd.DataFrame()

        # Market features
        if 'vix_entry' in trade_data.columns:
            features['vix_level'] = trade_data['vix_entry']
            features['vix_regime'] = pd.cut(
                trade_data['vix_entry'],
                bins=[0, 15, 20, 25, 100],
                labels=['LOW', 'NORMAL', 'HIGH', 'EXTREME']
            ).cat.codes

        if 'rsi_entry' in trade_data.columns:
            features['rsi'] = trade_data['rsi_entry']
            features['rsi_overbought'] = (trade_data['rsi_entry'] > 70).astype(int)
            features['rsi_oversold'] = (trade_data['rsi_entry'] < 30).astype(int)

        # Trade characteristics
        if 'strike' in trade_data.columns and 'underlying_price_entry' in trade_data.columns:
            features['moneyness'] = (
                trade_data['strike'] / trade_data['underlying_price_entry']
            )
            features['distance_to_strike_pct'] = (
                (trade_data['underlying_price_entry'] - trade_data['strike']) /
                trade_data['underlying_price_entry'] * 100
            )

        if 'premium' in trade_data.columns and 'strike' in trade_data.columns:
            features['premium_pct'] = (
                trade_data['premium'] / (trade_data['strike'] * 100) * 100
            )

        # Time features
        if 'entry_date' in trade_data.columns:
            entry_dates = pd.to_datetime(trade_data['entry_date'])
            features['day_of_week'] = entry_dates.dt.dayofweek
            features['week_of_month'] = (entry_dates.dt.day - 1) // 7
            features['month'] = entry_dates.dt.month
            features['is_monday'] = (entry_dates.dt.dayofweek == 0).astype(int)
            features['is_friday'] = (entry_dates.dt.dayofweek == 4).astype(int)

        if 'expiration' in trade_data.columns and 'entry_date' in trade_data.columns:
            dte = (
                pd.to_datetime(trade_data['expiration']) -
                pd.to_datetime(trade_data['entry_date'])
            ).dt.days
            features['days_to_expiration'] = dte
            features['dte_bucket'] = pd.cut(
                dte,
                bins=[0, 3, 7, 14, 30, 100],
                labels=['0-3', '4-7', '8-14', '15-30', '30+']
            ).cat.codes

        # Strategy features
        if 'strategy' in trade_data.columns:
            strategy_dummies = pd.get_dummies(
                trade_data['strategy'],
                prefix='strategy'
            )
            features = pd.concat([features, strategy_dummies], axis=1)

        # Regime features
        if 'regime_entry' in trade_data.columns:
            regime_dummies = pd.get_dummies(
                trade_data['regime_entry'],
                prefix='regime'
            )
            features = pd.concat([features, regime_dummies], axis=1)

        # Ticker features
        if 'ticker' in trade_data.columns:
            ticker_dummies = pd.get_dummies(
                trade_data['ticker'],
                prefix='ticker'
            )
            features = pd.concat([features, ticker_dummies], axis=1)

        return features

    def prepare_training_data(self) -> Tuple[pd.DataFrame, pd.Series]:
        """
        Prepare training data from historical trades

        Returns: (X, y) where X is features and y is binary outcome (WIN=1, LOSS=0)
        """
        # Get all closed trades
        df = self.logger.get_trade_history(days=365)  # Last year

        if df.empty or len(df) < config.ml.min_samples_for_training:
            print(f"⚠️  Not enough trades for training (need {config.ml.min_samples_for_training}, have {len(df)})")
            return pd.DataFrame(), pd.Series()

        # Filter to only closed trades with outcome
        df = df[df['exit_date'].notna() & df['outcome'].notna()].copy()

        if len(df) < config.ml.min_samples_for_training:
            print(f"⚠️  Not enough closed trades (need {config.ml.min_samples_for_training}, have {len(df)})")
            return pd.DataFrame(), pd.Series()

        # Create binary target: WIN=1, LOSS/BREAK_EVEN=0
        y = (df['outcome'] == 'WIN').astype(int)

        # Engineer features
        X = self.engineer_features(df, pd.DataFrame())

        # Remove any NaN values
        mask = ~(X.isna().any(axis=1) | y.isna())
        X = X[mask]
        y = y[mask]

        print(f"📊 Training data: {len(X)} samples, {len(X.columns)} features")
        print(f"   Class distribution: WIN={y.sum()} ({y.mean()*100:.1f}%), LOSS={len(y)-y.sum()}")

        return X, y

    def train(self) -> Dict[str, any]:
        """
        Train the XGBoost model

        Returns: Training metrics
        """
        if not SKLEARN_AVAILABLE:
            print("❌ ML libraries not available")
            return {}

        print("🤖 Training ML model...")

        # Prepare data
        X, y = self.prepare_training_data()

        if X.empty:
            print("❌ No training data available")
            return {}

        # Store feature columns
        self.feature_columns = X.columns.tolist()

        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y,
            test_size=config.ml.test_size,
            random_state=config.ml.random_state,
            stratify=y if len(np.unique(y)) > 1 else None
        )

        # Train XGBoost model
        self.model = xgb.XGBClassifier(**config.ml.xgb_params)
        self.model.fit(X_train, y_train)

        # Evaluate
        y_pred = self.model.predict(X_test)
        y_pred_proba = self.model.predict_proba(X_test)[:, 1]

        accuracy = accuracy_score(y_test, y_pred)
        auc = roc_auc_score(y_test, y_pred_proba) if len(np.unique(y_test)) > 1 else 0.5

        # Cross-validation
        cv_scores = cross_val_score(
            self.model, X, y, cv=min(5, len(X)),
            scoring='accuracy'
        )

        # Feature importance
        feature_importance = pd.DataFrame({
            'feature': self.feature_columns,
            'importance': self.model.feature_importances_
        }).sort_values('importance', ascending=False)

        metrics = {
            'accuracy': accuracy,
            'auc': auc,
            'cv_accuracy_mean': cv_scores.mean(),
            'cv_accuracy_std': cv_scores.std(),
            'train_samples': len(X_train),
            'test_samples': len(X_test),
            'features': len(self.feature_columns),
            'top_features': feature_importance.head(10).to_dict('records')
        }

        print(f"✅ Model trained!")
        print(f"   Accuracy: {accuracy:.2%}")
        print(f"   AUC: {auc:.2f}")
        print(f"   CV Accuracy: {cv_scores.mean():.2%} ± {cv_scores.std():.2%}")

        print(f"\n📊 Top Features:")
        for _, row in feature_importance.head(5).iterrows():
            print(f"   {row['feature']}: {row['importance']:.4f}")

        # Save model
        self.save_model(metrics)

        return metrics

    def predict(self, trade_features: Dict) -> Tuple[float, float]:
        """
        Predict trade outcome

        Args:
            trade_features: Dictionary of trade features

        Returns: (prediction, confidence)
            prediction: 0-1 probability of winning
            confidence: 0-1 confidence in prediction
        """
        if self.model is None:
            print("⚠️  Model not trained, returning default prediction")
            return 0.5, 0.0

        # Convert to DataFrame
        df = pd.DataFrame([trade_features])

        # Engineer features
        X = self.engineer_features(df, pd.DataFrame())

        # Ensure all feature columns exist
        for col in self.feature_columns:
            if col not in X.columns:
                X[col] = 0

        # Ensure same column order
        X = X[self.feature_columns]

        # Predict
        prediction = self.model.predict_proba(X)[0, 1]

        # Confidence based on how far from 0.5 the prediction is
        confidence = abs(prediction - 0.5) * 2

        return float(prediction), float(confidence)

    def save_model(self, metrics: Dict = None):
        """Save model to disk"""
        if self.model is None:
            return

        # Save model
        with open(self.model_path, 'wb') as f:
            pickle.dump(self.model, f)

        # Save metadata
        metadata = {
            'model_version': self.model_version,
            'feature_columns': self.feature_columns,
            'trained_at': datetime.now().isoformat(),
            'metrics': metrics or {}
        }

        with open(self.metadata_path, 'w') as f:
            json.dump(metadata, f, indent=2)

        print(f"💾 Model saved to {self.model_path}")

    def load_model(self):
        """Load model from disk"""
        if not self.model_path.exists():
            print("ℹ️  No saved model found")
            return

        try:
            # Load model
            with open(self.model_path, 'rb') as f:
                self.model = pickle.load(f)

            # Load metadata
            if self.metadata_path.exists():
                with open(self.metadata_path, 'r') as f:
                    metadata = json.load(f)

                self.feature_columns = metadata.get('feature_columns', [])
                self.model_version = metadata.get('model_version', '1.0.0')

                print(f"✅ Model loaded from {self.model_path}")
                print(f"   Version: {self.model_version}")
                print(f"   Features: {len(self.feature_columns)}")

                if 'metrics' in metadata and metadata['metrics']:
                    m = metadata['metrics']
                    print(f"   Accuracy: {m.get('accuracy', 0):.2%}")

        except Exception as e:
            print(f"❌ Error loading model: {e}")
            self.model = None

    def get_model_stats(self) -> Dict:
        """Get model statistics"""
        if self.model is None:
            return {'status': 'not_trained'}

        metadata = {}
        if self.metadata_path.exists():
            with open(self.metadata_path, 'r') as f:
                metadata = json.load(f)

        return {
            'status': 'trained',
            'version': self.model_version,
            'features': len(self.feature_columns),
            'trained_at': metadata.get('trained_at', 'unknown'),
            'metrics': metadata.get('metrics', {})
        }


def create_synthetic_trade_data(n_samples: int = 200) -> pd.DataFrame:
    """
    Create synthetic trade data for bootstrapping the ML model

    This generates realistic-looking trade data based on SPY historical patterns
    """
    print(f"🔄 Creating {n_samples} synthetic trades for ML bootstrap...")

    np.random.seed(42)

    trades = []
    cumulative_pnl = 0

    for i in range(n_samples):
        # Random market regime
        regime = np.random.choice([
            'BULLISH_TRENDING', 'BEARISH_TRENDING', 'RANGE_BOUND',
            'HIGH_VOL', 'LOW_VOL'
        ], p=[0.25, 0.15, 0.30, 0.15, 0.15])

        # VIX based on regime
        if regime == 'HIGH_VOL':
            vix = np.random.uniform(25, 35)
        elif regime == 'LOW_VOL':
            vix = np.random.uniform(10, 15)
        else:
            vix = np.random.uniform(15, 22)

        # RSI
        if regime == 'BULLISH_TRENDING':
            rsi = np.random.uniform(50, 70)
        elif regime == 'BEARISH_TRENDING':
            rsi = np.random.uniform(30, 50)
        else:
            rsi = np.random.uniform(40, 60)

        # Strategy based on regime
        if regime in ['BULLISH_TRENDING', 'LOW_VOL']:
            strategy = 'cash_secured_put'
        elif regime == 'RANGE_BOUND':
            strategy = np.random.choice(['cash_secured_put', 'iron_condor'])
        else:
            strategy = 'cash_secured_put'  # Simplified

        # Trade parameters
        ticker = np.random.choice(['SPY', 'QQQ'], p=[0.8, 0.2])
        underlying_price = np.random.uniform(440, 460)
        strike = underlying_price * np.random.uniform(0.95, 0.98)
        contracts = np.random.choice([1, 2, 3], p=[0.5, 0.3, 0.2])
        premium = strike * 0.004 * 100 * contracts

        # DTE
        dte = np.random.choice([3, 5, 7, 10], p=[0.2, 0.3, 0.4, 0.1])

        # Outcome based on regime and parameters
        # Bullish regime + selling puts = higher win rate
        base_win_prob = 0.65

        if regime == 'BULLISH_TRENDING' and strategy == 'cash_secured_put':
            win_prob = 0.75
        elif regime == 'HIGH_VOL':
            win_prob = 0.55
        elif vix > 25:
            win_prob = 0.50
        else:
            win_prob = base_win_prob

        # Adjust for RSI
        if strategy == 'cash_secured_put' and rsi > 65:
            win_prob *= 0.9  # Overbought = lower win rate for puts

        outcome = 'WIN' if np.random.random() < win_prob else 'LOSS'

        # P&L
        if outcome == 'WIN':
            pnl = premium * np.random.uniform(0.4, 0.7)  # 40-70% of max profit
        else:
            pnl = -premium * np.random.uniform(0.5, 1.5)  # 50-150% loss

        cumulative_pnl += pnl

        # Create trade record
        entry_date = date.today() - timedelta(days=np.random.randint(1, 180))
        exit_date = entry_date + timedelta(days=np.random.randint(1, dte))

        trades.append({
            'entry_date': entry_date,
            'exit_date': exit_date,
            'ticker': ticker,
            'strategy': strategy,
            'option_type': 'PUT',
            'strike': strike,
            'expiration': entry_date + timedelta(days=dte),
            'contracts': contracts,
            'premium': premium,
            'underlying_price_entry': underlying_price,
            'vix_entry': vix,
            'regime_entry': regime,
            'rsi_entry': rsi,
            'profit_loss': pnl,
            'outcome': outcome,
            'days_held': (exit_date - entry_date).days,
            'return_pct': (pnl / premium * 100)
        })

    df = pd.DataFrame(trades)

    win_rate = (df['outcome'] == 'WIN').mean()
    total_pnl = df['profit_loss'].sum()

    print(f"✅ Synthetic data created:")
    print(f"   Win Rate: {win_rate:.1%}")
    print(f"   Total P&L: ${total_pnl:,.2f}")

    return df


if __name__ == "__main__":
    # Test ML model
    print("\n🧪 Testing ML Model\n")

    if not SKLEARN_AVAILABLE:
        print("⚠️  ML libraries not installed")
        print("   Run: pip install xgboost scikit-learn")
        exit(0)

    # Create synthetic data
    synthetic_df = create_synthetic_trade_data(200)

    # Save to database for training
    logger = TradeLogger()
    # Note: In real usage, trades would be logged via log_trade_entry/exit

    # Initialize model
    model = MLModel()

    # For testing, we'll manually prepare data
    X = model.engineer_features(synthetic_df, pd.DataFrame())
    y = (synthetic_df['outcome'] == 'WIN').astype(int)

    if not X.empty:
        print(f"\n📊 Features engineered: {len(X.columns)} features")
        print(f"   Sample features: {X.columns[:5].tolist()}")

        # Store and train
        model.feature_columns = X.columns.tolist()

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )

        model.model = xgb.XGBClassifier(**config.ml.xgb_params)
        model.model.fit(X_train, y_train)

        y_pred = model.model.predict(X_test)
        accuracy = accuracy_score(y_test, y_pred)

        print(f"\n✅ Model trained: {accuracy:.1%} accuracy")

        # Test prediction
        test_features = synthetic_df.iloc[0].to_dict()
        prediction, confidence = model.predict(test_features)

        print(f"\n🔮 Test Prediction:")
        print(f"   Win Probability: {prediction:.1%}")
        print(f"   Confidence: {confidence:.1%}")

    print("\n✅ ML model tests complete!")
