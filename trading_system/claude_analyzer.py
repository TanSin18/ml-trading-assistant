"""
Claude API integration for market analysis and trade recommendations.
This is the AI brain of the trading system.
"""

import anthropic
import json
from typing import Dict, List, Optional, Any
from datetime import datetime, date
from dataclasses import dataclass, asdict

from trading_system.config import config


@dataclass
class MarketRegime:
    """Market regime classification"""
    regime: str  # BULLISH_TRENDING, BEARISH_TRENDING, HIGH_VOL, LOW_VOL, RANGE_BOUND
    confidence: float  # 0-1
    characteristics: List[str]
    recommended_strategy: str


@dataclass
class TradeRecommendation:
    """Individual trade recommendation"""
    ticker: str
    strategy: str  # cash_secured_put, iron_condor, call_spread
    strike: float
    strike2: Optional[float]  # For spreads
    expiration: str
    premium: float
    probability: float  # Estimated probability of profit
    max_risk: float
    contracts: int
    reasoning: str
    entry_criteria: str
    exit_criteria: str


@dataclass
class AnalysisResult:
    """Complete analysis result from Claude"""
    timestamp: datetime
    regime: MarketRegime
    trades: List[TradeRecommendation]
    existing_positions_status: str
    action_items: List[str]
    risk_summary: str
    raw_response: str


class ClaudeAnalyzer:
    """Interface to Claude API for trading analysis"""

    def __init__(self):
        self.api_key = config.api.anthropic_api_key
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY not set in environment")

        self.client = anthropic.Anthropic(api_key=self.api_key)
        self.model = "claude-sonnet-4-5-20250929"

        # Token usage tracking
        self.total_input_tokens = 0
        self.total_output_tokens = 0

    def _create_morning_briefing_prompt(self, market_data: Dict[str, Any],
                                       current_positions: List[Dict] = None) -> str:
        """Create prompt for morning market analysis"""

        # Extract key data
        spy_data = market_data['tickers'].get('SPY', {})
        vix_data = market_data['tickers'].get('VIX', {})

        spy_price = spy_data.get('price', 0)
        spy_change = spy_data.get('price_change', 0)
        vix_level = vix_data.get('price', 0)
        vix_change = vix_data.get('price_change', 0)

        indicators = spy_data.get('indicators', {})

        # Format current positions
        positions_text = "None"
        if current_positions and len(current_positions) > 0:
            positions_text = "\n".join([
                f"- {p['strategy']} {p['ticker']} ${p['strike']} exp {p['expiration']}: "
                f"Entry ${p['premium']:.2f}, Current P&L ${p.get('current_pnl', 0):.2f}"
                for p in current_positions
            ])

        prompt = f"""You are an expert options trading analyst. Analyze today's market and provide actionable trade recommendations.

CURRENT DATA:
Date: {market_data['timestamp'].strftime('%Y-%m-%d')}
SPY Price: ${spy_price:.2f}
SPY Change: {spy_change:+.2f}%
VIX Level: {vix_level:.2f}
VIX Change: {vix_change:+.2f}%
Volatility Regime: {market_data.get('volatility_regime', 'UNKNOWN')}

TECHNICAL INDICATORS:
RSI (14): {indicators.get('rsi_14', 0):.2f}
MACD: {indicators.get('macd', 0):.2f}
MACD Signal: {indicators.get('macd_signal', 0):.2f}
20-day MA: ${indicators.get('ma_20', 0):.2f}
50-day MA: ${indicators.get('ma_50', 0):.2f}
BB Width: {indicators.get('bb_width', 0):.2f}
20-day Volatility: {indicators.get('volatility_20', 0):.2f}%
Volume Ratio: {indicators.get('volume_ratio', 0):.2f}x

MY CURRENT POSITIONS:
{positions_text}

MY ACCOUNT:
Capital: ${config.trading.total_capital:,.0f}
Max Risk/Trade: ${config.trading.max_risk_per_trade:,.0f}
Max Positions: {config.trading.max_positions}
Current Positions: {len(current_positions) if current_positions else 0}

TRADING PREFERENCES:
- Strategies: Cash-secured puts (bullish), Iron condors (neutral), Call spreads (bearish)
- Preferred tickers: {', '.join(config.trading.preferred_tickers)}
- DTE range: {config.trading.preferred_dte_min}-{config.trading.preferred_dte_max} days
- Delta range for puts: {config.strategy.csp_delta_min}-{config.strategy.csp_delta_max}
- Target premium: ${config.strategy.csp_min_premium}-${config.strategy.csp_max_premium} per contract

ANALYZE AND PROVIDE:

1. Market Regime Classification
   - Primary regime: [BULLISH_TRENDING/BEARISH_TRENDING/HIGH_VOL/LOW_VOL/RANGE_BOUND]
   - Confidence: [0-1]
   - Key characteristics: [list 3-5 key observations]

2. Today's Strategy Recommendation
   - Best strategy for this regime
   - Reasoning (technical + fundamental)

3. Specific Trade Setups (0-3 recommendations)
   For each trade:
   - Exact strikes and expiration
   - Expected premium
   - Probability of profit estimate
   - Max risk
   - Number of contracts
   - Detailed reasoning
   - Entry and exit criteria

4. Existing Positions Review
   - Any positions in danger?
   - Recommended adjustments?
   - Take profit opportunities?

5. Risk Assessment
   - Total portfolio risk
   - Max potential loss today
   - Any red flags?

6. Action Items
   - Specific tasks for today
   - Priority order

CRITICAL: Return your analysis as valid JSON in this exact format:
{{
  "regime": {{
    "regime": "REGIME_NAME",
    "confidence": 0.85,
    "characteristics": ["...", "...", "..."],
    "recommended_strategy": "STRATEGY_NAME"
  }},
  "trades": [
    {{
      "ticker": "SPY",
      "strategy": "cash_secured_put",
      "strike": 445.0,
      "strike2": null,
      "expiration": "2024-12-13",
      "premium": 125.0,
      "probability": 0.78,
      "max_risk": 500.0,
      "contracts": 2,
      "reasoning": "...",
      "entry_criteria": "...",
      "exit_criteria": "..."
    }}
  ],
  "existing_positions_status": "...",
  "action_items": ["...", "..."],
  "risk_summary": "..."
}}

Focus on HIGH PROBABILITY setups only. Quality over quantity.
"""

        return prompt

    def _create_position_monitor_prompt(self, positions: List[Dict]) -> str:
        """Create prompt for position monitoring"""

        positions_detail = "\n\n".join([
            f"""Position {i+1}:
- Strategy: {p['strategy']}
- Ticker: {p['ticker']} ${p['strike']} {p['option_type']}
- Expiration: {p['expiration']}
- Entry Premium: ${p['premium']:.2f}
- Current Price: ${p.get('current_option_price', 0):.2f}
- Current P&L: ${p.get('current_pnl', 0):.2f}
- Days Held: {p.get('days_held', 0)}
- Underlying Price: ${p.get('underlying_price', 0):.2f}"""
            for i, p in enumerate(positions)
        ])

        prompt = f"""Quick position review. For each position, recommend: HOLD, CLOSE (profit), CLOSE (loss), or ADJUST.

CURRENT POSITIONS:
{positions_detail}

PROFIT TARGET: Close at 50% of max profit
STOP LOSS: Close at 2x initial credit (100% loss)

For each position provide:
1. Current status (winning/losing/at-risk)
2. Recommended action
3. Brief reasoning
4. Urgency (LOW/MEDIUM/HIGH)

Return as JSON:
{{
  "positions": [
    {{
      "position_id": 1,
      "action": "HOLD",
      "reasoning": "...",
      "urgency": "LOW",
      "current_pnl": 75.0
    }}
  ],
  "urgent_actions": ["..."],
  "overall_status": "..."
}}
"""
        return prompt

    def _create_evening_review_prompt(self, daily_data: Dict[str, Any]) -> str:
        """Create prompt for end-of-day review"""

        prompt = f"""End of day analysis.

TODAY'S ACTIVITY:
Date: {daily_data.get('date', datetime.now().date())}
Trades Executed: {len(daily_data.get('trades_executed', []))}
Positions Closed: {len(daily_data.get('positions_closed', []))}
Daily P&L: ${daily_data.get('daily_pnl', 0):.2f}
Open Positions: {len(daily_data.get('open_positions', []))}

TRADE DETAILS:
{json.dumps(daily_data.get('trades_executed', []), indent=2)}

ANALYZE:
1. Performance Review
   - Quality of execution
   - What worked well
   - What could improve

2. Open Positions Status
   - Overnight risk exposure
   - Positions to watch tomorrow

3. Tomorrow's Preparation
   - Key levels to watch
   - Potential setups
   - Calendar events

4. Key Learnings
   - Patterns observed
   - Mistakes to avoid

Return as JSON:
{{
  "performance_grade": "A/B/C/D/F",
  "strengths": ["...", "..."],
  "weaknesses": ["...", "..."],
  "overnight_risk": "LOW/MEDIUM/HIGH",
  "tomorrow_watch_list": ["...", "..."],
  "key_learnings": ["...", "..."]
}}
"""
        return prompt

    def analyze_market(self, market_data: Dict[str, Any],
                      current_positions: List[Dict] = None) -> AnalysisResult:
        """
        Perform morning market analysis

        Args:
            market_data: Market data from DataCollector
            current_positions: List of current open positions

        Returns:
            AnalysisResult with regime, trades, and recommendations
        """
        print("🤖 Calling Claude API for market analysis...")

        prompt = self._create_morning_briefing_prompt(market_data, current_positions)

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=4096,
                temperature=0.3,  # Lower temperature for more consistent analysis
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )

            # Track token usage
            self.total_input_tokens += response.usage.input_tokens
            self.total_output_tokens += response.usage.output_tokens

            # Extract response
            response_text = response.content[0].text

            # Parse JSON response
            # Try to find JSON in the response
            start_idx = response_text.find('{')
            end_idx = response_text.rfind('}') + 1

            if start_idx == -1 or end_idx == 0:
                raise ValueError("No JSON found in response")

            json_str = response_text[start_idx:end_idx]
            data = json.loads(json_str)

            # Parse regime
            regime_data = data.get('regime', {})
            regime = MarketRegime(
                regime=regime_data.get('regime', 'UNKNOWN'),
                confidence=regime_data.get('confidence', 0.5),
                characteristics=regime_data.get('characteristics', []),
                recommended_strategy=regime_data.get('recommended_strategy', '')
            )

            # Parse trades
            trades = []
            for trade_data in data.get('trades', []):
                trade = TradeRecommendation(
                    ticker=trade_data.get('ticker', ''),
                    strategy=trade_data.get('strategy', ''),
                    strike=float(trade_data.get('strike', 0)),
                    strike2=trade_data.get('strike2'),
                    expiration=trade_data.get('expiration', ''),
                    premium=float(trade_data.get('premium', 0)),
                    probability=float(trade_data.get('probability', 0)),
                    max_risk=float(trade_data.get('max_risk', 0)),
                    contracts=int(trade_data.get('contracts', 0)),
                    reasoning=trade_data.get('reasoning', ''),
                    entry_criteria=trade_data.get('entry_criteria', ''),
                    exit_criteria=trade_data.get('exit_criteria', '')
                )
                trades.append(trade)

            # Create result
            result = AnalysisResult(
                timestamp=datetime.now(),
                regime=regime,
                trades=trades,
                existing_positions_status=data.get('existing_positions_status', ''),
                action_items=data.get('action_items', []),
                risk_summary=data.get('risk_summary', ''),
                raw_response=response_text
            )

            print(f"✅ Analysis complete: {regime.regime} ({regime.confidence:.0%} confidence)")
            print(f"   Found {len(trades)} trade opportunities")
            print(f"   Tokens used: {response.usage.input_tokens} in, {response.usage.output_tokens} out")

            return result

        except Exception as e:
            print(f"❌ Error calling Claude API: {e}")
            # Return empty result on error
            return AnalysisResult(
                timestamp=datetime.now(),
                regime=MarketRegime("ERROR", 0.0, [str(e)], "STAY_OUT"),
                trades=[],
                existing_positions_status=f"Error: {e}",
                action_items=["Fix API error"],
                risk_summary="Analysis unavailable",
                raw_response=str(e)
            )

    def monitor_positions(self, positions: List[Dict]) -> Dict[str, Any]:
        """Monitor current positions and recommend actions"""

        if not positions:
            return {
                "positions": [],
                "urgent_actions": [],
                "overall_status": "No positions to monitor"
            }

        print(f"🔍 Monitoring {len(positions)} positions...")

        prompt = self._create_position_monitor_prompt(positions)

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=2048,
                temperature=0.2,
                messages=[{"role": "user", "content": prompt}]
            )

            self.total_input_tokens += response.usage.input_tokens
            self.total_output_tokens += response.usage.output_tokens

            response_text = response.content[0].text

            # Parse JSON
            start_idx = response_text.find('{')
            end_idx = response_text.rfind('}') + 1
            json_str = response_text[start_idx:end_idx]
            data = json.loads(json_str)

            print(f"✅ Position monitoring complete")
            return data

        except Exception as e:
            print(f"❌ Error monitoring positions: {e}")
            return {
                "positions": [],
                "urgent_actions": [f"Error: {e}"],
                "overall_status": "Monitoring unavailable"
            }

    def evening_review(self, daily_data: Dict[str, Any]) -> Dict[str, Any]:
        """Perform end-of-day review"""

        print("📊 Running evening review...")

        prompt = self._create_evening_review_prompt(daily_data)

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=2048,
                temperature=0.3,
                messages=[{"role": "user", "content": prompt}]
            )

            self.total_input_tokens += response.usage.input_tokens
            self.total_output_tokens += response.usage.output_tokens

            response_text = response.content[0].text

            # Parse JSON
            start_idx = response_text.find('{')
            end_idx = response_text.rfind('}') + 1
            json_str = response_text[start_idx:end_idx]
            data = json.loads(json_str)

            print(f"✅ Evening review complete: Grade {data.get('performance_grade', 'N/A')}")
            return data

        except Exception as e:
            print(f"❌ Error in evening review: {e}")
            return {
                "performance_grade": "ERROR",
                "strengths": [],
                "weaknesses": [str(e)],
                "overnight_risk": "UNKNOWN",
                "tomorrow_watch_list": [],
                "key_learnings": []
            }

    def get_token_usage_summary(self) -> Dict[str, Any]:
        """Get token usage statistics and cost estimate"""

        # Pricing (as of Jan 2025)
        # Sonnet 4.5: $3 per million input tokens, $15 per million output tokens
        input_cost = (self.total_input_tokens / 1_000_000) * 3.0
        output_cost = (self.total_output_tokens / 1_000_000) * 15.0
        total_cost = input_cost + output_cost

        return {
            "input_tokens": self.total_input_tokens,
            "output_tokens": self.total_output_tokens,
            "total_tokens": self.total_input_tokens + self.total_output_tokens,
            "estimated_cost": total_cost,
            "input_cost": input_cost,
            "output_cost": output_cost
        }


if __name__ == "__main__":
    # Test Claude analyzer
    print("\n🧪 Testing Claude Analyzer\n")

    analyzer = ClaudeAnalyzer()

    # Mock market data
    mock_data = {
        'timestamp': datetime.now(),
        'volatility_regime': 'LOW_VOL',
        'vix_level': 13.5,
        'vix_change': -2.1,
        'tickers': {
            'SPY': {
                'price': 455.32,
                'price_change': 0.4,
                'indicators': {
                    'rsi_14': 58.3,
                    'macd': 1.2,
                    'macd_signal': 0.8,
                    'ma_20': 452.1,
                    'ma_50': 448.5,
                    'bb_width': 8.5,
                    'volatility_20': 12.3,
                    'volume_ratio': 0.95
                }
            },
            'VIX': {
                'price': 13.5,
                'price_change': -2.1
            }
        }
    }

    # Test analysis
    if analyzer.api_key:
        result = analyzer.analyze_market(mock_data, [])

        print(f"\n📊 Analysis Result:")
        print(f"Regime: {result.regime.regime} ({result.regime.confidence:.0%} confidence)")
        print(f"Recommended Strategy: {result.regime.recommended_strategy}")
        print(f"Trade Recommendations: {len(result.trades)}")

        for i, trade in enumerate(result.trades, 1):
            print(f"\nTrade {i}:")
            print(f"  {trade.ticker} {trade.strategy}")
            print(f"  Strike: ${trade.strike}")
            print(f"  Premium: ${trade.premium}")
            print(f"  Probability: {trade.probability:.0%}")

        # Usage summary
        usage = analyzer.get_token_usage_summary()
        print(f"\n💰 Token Usage:")
        print(f"  Total tokens: {usage['total_tokens']:,}")
        print(f"  Estimated cost: ${usage['estimated_cost']:.4f}")
    else:
        print("⚠️  Skipping API test (no API key set)")

    print("\n✅ Claude analyzer tests complete!")
