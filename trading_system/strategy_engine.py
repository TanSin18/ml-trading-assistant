"""
Strategy engine for evaluating and executing trading strategies.
Implements cash-secured puts, iron condors, and call spreads.
"""

from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime, date, timedelta
import numpy as np

from trading_system.config import config


@dataclass
class PositionSizing:
    """Position sizing recommendation"""
    contracts: int
    capital_required: float
    max_risk: float
    risk_percent: float
    reasoning: str


@dataclass
class StrategySignal:
    """Trading strategy signal"""
    ticker: str
    strategy_name: str
    confidence: float  # 0-1
    strike: float
    strike2: Optional[float]  # For spreads
    expiration: date
    expected_premium: float
    max_risk: float
    position_sizing: PositionSizing
    reasoning: str
    entry_rules: List[str]
    exit_rules: List[str]


class StrategyEngine:
    """Evaluates market conditions and generates strategy signals"""

    def __init__(self):
        self.config = config

    def classify_market_regime(self, market_data: Dict) -> str:
        """
        Classify current market regime based on technical indicators

        Returns: BULLISH_TRENDING, BEARISH_TRENDING, RANGE_BOUND, HIGH_VOL, LOW_VOL
        """
        spy_data = market_data['tickers'].get('SPY', {})
        indicators = spy_data.get('indicators', {})

        price = spy_data.get('price', 0)
        ma_20 = indicators.get('ma_20', 0)
        ma_50 = indicators.get('ma_50', 0)
        rsi = indicators.get('rsi_14', 50)
        volatility = indicators.get('volatility_20', 15)
        vix_level = market_data.get('vix_level', 15)

        # Trend determination
        if price > ma_20 and ma_20 > ma_50 and rsi > 50:
            trend = "BULLISH_TRENDING"
        elif price < ma_20 and ma_20 < ma_50 and rsi < 50:
            trend = "BEARISH_TRENDING"
        else:
            trend = "RANGE_BOUND"

        # Volatility overlay
        if vix_level > self.config.strategy.vix_high_threshold:
            return "HIGH_VOL"
        elif vix_level < self.config.strategy.vix_low_threshold:
            return "LOW_VOL"

        return trend

    def select_best_strategy(self, regime: str, vix_level: float) -> str:
        """
        Select optimal strategy for current market regime

        Returns: Strategy name
        """
        # Extreme volatility - stay out
        if vix_level > self.config.strategy.vix_extreme_threshold:
            return "STAY_OUT"

        strategy_map = {
            "BULLISH_TRENDING": "cash_secured_put",
            "LOW_VOL": "cash_secured_put",
            "RANGE_BOUND": "iron_condor",
            "BEARISH_TRENDING": "call_spread",
            "HIGH_VOL": "cash_secured_put"  # Sell premium in high vol (carefully)
        }

        return strategy_map.get(regime, "STAY_OUT")

    def calculate_position_size(self, strategy: str, premium: float,
                                max_risk: float, capital_available: float) -> PositionSizing:
        """
        Calculate optimal position size based on risk management rules

        Args:
            strategy: Strategy type
            premium: Expected premium per contract
            max_risk: Maximum risk per contract
            capital_available: Available capital

        Returns:
            PositionSizing recommendation
        """
        # Max contracts based on capital
        if strategy == "cash_secured_put":
            # Need capital to secure the put
            capital_per_contract = max_risk
        elif strategy in ["iron_condor", "call_spread"]:
            # Need capital for max loss on spread
            capital_per_contract = max_risk
        else:
            capital_per_contract = max_risk

        max_contracts_by_capital = int(capital_available / capital_per_contract)

        # Max contracts based on risk per trade limit
        max_contracts_by_risk = int(self.config.trading.max_risk_per_trade / max_risk)

        # Max contracts based on position limits
        max_contracts_by_limit = self.config.trading.max_positions

        # Take the minimum
        contracts = min(max_contracts_by_capital, max_contracts_by_risk, max_contracts_by_limit)
        contracts = max(1, contracts)  # At least 1 contract

        # Calculate totals
        total_capital = contracts * capital_per_contract
        total_risk = contracts * max_risk
        risk_percent = (total_risk / self.config.trading.total_capital) * 100

        reasoning = []
        if contracts == max_contracts_by_capital:
            reasoning.append(f"Limited by available capital (${capital_available:,.0f})")
        if contracts == max_contracts_by_risk:
            reasoning.append(f"Limited by risk per trade (${self.config.trading.max_risk_per_trade:,.0f})")
        if contracts == max_contracts_by_limit:
            reasoning.append(f"Limited by position limit ({self.config.trading.max_positions})")

        return PositionSizing(
            contracts=contracts,
            capital_required=total_capital,
            max_risk=total_risk,
            risk_percent=risk_percent,
            reasoning="; ".join(reasoning) if reasoning else "Standard sizing"
        )

    def evaluate_cash_secured_put(self, ticker: str, market_data: Dict,
                                  capital_available: float) -> Optional[StrategySignal]:
        """
        Evaluate cash-secured put opportunity

        Sell puts 3-5% out of the money, collect premium
        """
        ticker_data = market_data['tickers'].get(ticker, {})
        if not ticker_data:
            return None

        current_price = ticker_data.get('price', 0)
        indicators = ticker_data.get('indicators', {})

        # Check if conditions are favorable
        rsi = indicators.get('rsi_14', 50)
        ma_20 = indicators.get('ma_20', current_price)

        # Want: RSI not overbought, price near support
        if rsi > 70:
            return None  # Overbought, not ideal for selling puts

        # Calculate strike price (3-5% OTM)
        otm_percent = self.config.strategy.csp_otm_percent
        strike = round(current_price * (1 - otm_percent), 0)

        # Estimate premium (simplified - would need options data)
        # Rule of thumb: ~0.3-0.5% of strike for 5-7 DTE puts
        estimated_premium = strike * 0.004 * 100  # Per contract

        # Check if premium meets minimum
        if estimated_premium < self.config.strategy.csp_min_premium:
            return None

        # Max risk is full strike price (if stock goes to 0)
        max_risk = strike * 100  # But we'll use a more realistic risk
        realistic_risk = estimated_premium * 2  # 2x credit as max loss

        # Position sizing
        position_sizing = self.calculate_position_size(
            "cash_secured_put",
            estimated_premium,
            strike * 100,  # Capital required
            capital_available
        )

        # Expiration (prefer Friday)
        days_to_friday = (4 - datetime.now().weekday()) % 7
        if days_to_friday < self.config.trading.preferred_dte_min:
            days_to_friday += 7
        expiration = datetime.now().date() + timedelta(days=days_to_friday)

        # Build signal
        signal = StrategySignal(
            ticker=ticker,
            strategy_name="cash_secured_put",
            confidence=0.75,  # Would be calculated based on technical analysis
            strike=strike,
            strike2=None,
            expiration=expiration,
            expected_premium=estimated_premium * position_sizing.contracts,
            max_risk=realistic_risk * position_sizing.contracts,
            position_sizing=position_sizing,
            reasoning=(
                f"Selling {ticker} ${strike:.0f} puts with {days_to_friday} DTE. "
                f"RSI: {rsi:.1f}, Price vs 20MA: {((current_price/ma_20-1)*100):+.1f}%. "
                f"Collect ${estimated_premium:.0f} premium per contract."
            ),
            entry_rules=[
                f"Enter when {ticker} > ${ma_20:.2f} (above 20-day MA)",
                f"RSI between 30-65 (currently {rsi:.1f})",
                f"VIX < {self.config.strategy.vix_high_threshold}",
                f"Fill at ${estimated_premium:.0f} or better"
            ],
            exit_rules=[
                f"Take profit at 50% of max profit (${estimated_premium*0.5:.0f})",
                f"Stop loss at 100% loss (${estimated_premium:.0f})",
                f"Hold to expiration if profitable",
                f"Roll out if {ticker} approaches strike"
            ]
        )

        return signal

    def evaluate_iron_condor(self, ticker: str, market_data: Dict,
                            capital_available: float) -> Optional[StrategySignal]:
        """
        Evaluate iron condor opportunity

        Sell OTM call and put, buy further OTM for protection
        """
        ticker_data = market_data['tickers'].get(ticker, {})
        if not ticker_data:
            return None

        current_price = ticker_data.get('price', 0)
        indicators = ticker_data.get('indicators', {})
        volatility = indicators.get('volatility_20', 15)

        # Iron condors work best in low volatility, range-bound markets
        if volatility > 20:
            return None  # Too much volatility

        # Calculate strikes (simplified)
        wing_width = self.config.strategy.ic_wing_width

        # Put side: 5-7% below current price
        short_put_strike = round(current_price * 0.95, 0)
        long_put_strike = short_put_strike - wing_width

        # Call side: 5-7% above current price
        short_call_strike = round(current_price * 1.05, 0)
        long_call_strike = short_call_strike + wing_width

        # Estimate premium (simplified)
        estimated_premium = wing_width * 10  # Very rough estimate
        max_risk = wing_width * 100 - estimated_premium

        if estimated_premium < self.config.strategy.ic_min_premium:
            return None

        position_sizing = self.calculate_position_size(
            "iron_condor",
            estimated_premium,
            max_risk,
            capital_available
        )

        expiration = datetime.now().date() + timedelta(days=7)

        signal = StrategySignal(
            ticker=ticker,
            strategy_name="iron_condor",
            confidence=0.70,
            strike=short_put_strike,
            strike2=short_call_strike,
            expiration=expiration,
            expected_premium=estimated_premium * position_sizing.contracts,
            max_risk=max_risk * position_sizing.contracts,
            position_sizing=position_sizing,
            reasoning=(
                f"Iron condor on {ticker}: Sell ${short_put_strike:.0f}P/${short_call_strike:.0f}C, "
                f"Buy ${long_put_strike:.0f}P/${long_call_strike:.0f}C. "
                f"Profit if {ticker} stays between ${short_put_strike:.0f}-${short_call_strike:.0f}."
            ),
            entry_rules=[
                f"{ticker} trading range-bound",
                f"Volatility < 20% (currently {volatility:.1f}%)",
                f"Collect ${estimated_premium:.0f} or better per spread"
            ],
            exit_rules=[
                "Close at 50% of max profit",
                "Stop loss at 2x credit received",
                "Manage early if one side tested"
            ]
        )

        return signal

    def evaluate_call_spread(self, ticker: str, market_data: Dict,
                            capital_available: float) -> Optional[StrategySignal]:
        """
        Evaluate bearish call spread opportunity

        Used in bearish conditions
        """
        ticker_data = market_data['tickers'].get(ticker, {})
        if not ticker_data:
            return None

        current_price = ticker_data.get('price', 0)
        indicators = ticker_data.get('indicators', {})

        # Check for bearish signals
        rsi = indicators.get('rsi_14', 50)
        ma_20 = indicators.get('ma_20', current_price)

        if rsi < 30 or current_price > ma_20:
            return None  # Not bearish enough

        # Calculate strikes
        wing_width = self.config.strategy.cs_wing_width
        short_call_strike = round(current_price * 1.02, 0)  # 2% above
        long_call_strike = short_call_strike + wing_width

        estimated_premium = wing_width * 15  # Rough estimate
        max_risk = wing_width * 100 - estimated_premium

        if estimated_premium < self.config.strategy.cs_min_premium:
            return None

        position_sizing = self.calculate_position_size(
            "call_spread",
            estimated_premium,
            max_risk,
            capital_available
        )

        expiration = datetime.now().date() + timedelta(days=7)

        signal = StrategySignal(
            ticker=ticker,
            strategy_name="call_spread",
            confidence=0.65,
            strike=short_call_strike,
            strike2=long_call_strike,
            expiration=expiration,
            expected_premium=estimated_premium * position_sizing.contracts,
            max_risk=max_risk * position_sizing.contracts,
            position_sizing=position_sizing,
            reasoning=(
                f"Bearish call spread: Sell ${short_call_strike:.0f}C, "
                f"Buy ${long_call_strike:.0f}C. Profit if {ticker} stays below ${short_call_strike:.0f}."
            ),
            entry_rules=[
                f"{ticker} showing bearish signals",
                f"RSI < 50 (currently {rsi:.1f})",
                f"Collect ${estimated_premium:.0f} or better"
            ],
            exit_rules=[
                "Close at 50% profit",
                "Stop at 100% loss",
                "Roll down if market continues lower"
            ]
        )

        return signal

    def find_trade_opportunities(self, market_data: Dict,
                                current_positions: List[Dict],
                                capital_available: float) -> List[StrategySignal]:
        """
        Find and rank trade opportunities based on current market

        This is the main function called by the daily routine
        """
        print("🔍 Scanning for trade opportunities...")

        opportunities = []

        # Classify market regime
        regime = self.classify_market_regime(market_data)
        vix_level = market_data.get('vix_level', 15)

        print(f"   Market Regime: {regime}")
        print(f"   VIX Level: {vix_level:.2f}")

        # Check if we're at position limit
        if len(current_positions) >= self.config.trading.max_positions:
            print(f"   ⚠️  At position limit ({self.config.trading.max_positions})")
            return []

        # Select best strategy for regime
        recommended_strategy = self.select_best_strategy(regime, vix_level)

        if recommended_strategy == "STAY_OUT":
            print("   ⚠️  Market conditions not favorable - STAY OUT")
            return []

        print(f"   Recommended Strategy: {recommended_strategy}")

        # Evaluate strategies for each ticker
        for ticker in self.config.trading.preferred_tickers:
            # Check ticker position limit
            ticker_positions = len([p for p in current_positions if p['ticker'] == ticker])
            if ticker_positions >= self.config.trading.max_positions_per_ticker:
                print(f"   ⚠️  {ticker}: At position limit")
                continue

            if recommended_strategy == "cash_secured_put":
                signal = self.evaluate_cash_secured_put(ticker, market_data, capital_available)
            elif recommended_strategy == "iron_condor":
                signal = self.evaluate_iron_condor(ticker, market_data, capital_available)
            elif recommended_strategy == "call_spread":
                signal = self.evaluate_call_spread(ticker, market_data, capital_available)
            else:
                signal = None

            if signal:
                opportunities.append(signal)
                print(f"   ✅ {ticker}: {signal.strategy_name} - "
                      f"${signal.expected_premium:.0f} premium, "
                      f"{signal.confidence:.0%} confidence")

        # Sort by confidence
        opportunities.sort(key=lambda x: x.confidence, reverse=True)

        print(f"\n   Found {len(opportunities)} opportunities")
        return opportunities

    def check_position_exit(self, position: Dict, current_price: float) -> Tuple[str, str]:
        """
        Check if a position should be exited

        Returns: (action, reasoning)
        Actions: HOLD, CLOSE_PROFIT, CLOSE_LOSS, ROLL, ADJUST
        """
        entry_premium = position['premium']
        current_option_price = position.get('current_option_price', 0)
        days_held = position.get('days_held', 0)
        dte = position.get('days_to_expiration', 7)

        # Calculate current P&L
        pnl = entry_premium - current_option_price
        pnl_percent = (pnl / entry_premium) if entry_premium > 0 else 0

        # Profit target: 50% of max profit
        if pnl_percent >= self.config.trading.profit_take_threshold:
            return "CLOSE_PROFIT", f"Reached {pnl_percent:.0%} profit target"

        # Stop loss: 100% loss (2x credit)
        if current_option_price >= entry_premium * self.config.trading.stop_loss_threshold:
            return "CLOSE_LOSS", f"Hit stop loss at {pnl_percent:.0%} loss"

        # Time-based exit: 2 days to expiration
        if dte <= 2:
            if pnl > 0:
                return "CLOSE_PROFIT", "Near expiration with profit"
            else:
                return "HOLD", "Near expiration, let it expire"

        # Underlying price approaching strike
        strike = position['strike']
        distance_to_strike = abs(current_price - strike) / strike

        if distance_to_strike < 0.02:  # Within 2% of strike
            return "ADJUST", "Underlying approaching strike, consider roll"

        return "HOLD", "Position within parameters"


if __name__ == "__main__":
    # Test strategy engine
    print("\n🧪 Testing Strategy Engine\n")

    engine = StrategyEngine()

    # Mock market data
    mock_data = {
        'vix_level': 13.5,
        'tickers': {
            'SPY': {
                'price': 455.32,
                'indicators': {
                    'rsi_14': 58.3,
                    'ma_20': 452.1,
                    'ma_50': 448.5,
                    'volatility_20': 12.3
                }
            }
        }
    }

    # Test regime classification
    regime = engine.classify_market_regime(mock_data)
    print(f"Market Regime: {regime}")

    # Test strategy selection
    strategy = engine.select_best_strategy(regime, 13.5)
    print(f"Recommended Strategy: {strategy}")

    # Test opportunity finding
    opportunities = engine.find_trade_opportunities(mock_data, [], 10000)
    print(f"\nFound {len(opportunities)} opportunities")

    for opp in opportunities:
        print(f"\n{opp.ticker} {opp.strategy_name}:")
        print(f"  Strike: ${opp.strike:.0f}")
        print(f"  Premium: ${opp.expected_premium:.0f}")
        print(f"  Confidence: {opp.confidence:.0%}")
        print(f"  Contracts: {opp.position_sizing.contracts}")

    print("\n✅ Strategy engine tests complete!")
