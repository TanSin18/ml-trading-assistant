"""
Daily trading routine orchestrator.
Coordinates data collection, analysis, and recommendations.
"""

from datetime import datetime, date
from typing import Dict, List, Optional
import time

from trading_system.config import config
from trading_system.data_collector import DataCollector
from trading_system.claude_analyzer import ClaudeAnalyzer
from trading_system.strategy_engine import StrategyEngine
from trading_system.trade_logger import TradeLogger
from trading_system.ml_model import MLModel


class DailyRoutine:
    """Orchestrates daily trading workflow"""

    def __init__(self):
        self.collector = DataCollector()
        self.analyzer = ClaudeAnalyzer()
        self.strategy = StrategyEngine()
        self.logger = TradeLogger()
        self.ml_model = MLModel()

    def morning_briefing(self) -> Dict:
        """
        Morning market analysis and trade recommendations

        This is called at 6:00 AM before market open
        """
        print("\n" + "="*60)
        print("🌅 MORNING BRIEFING")
        print("="*60)
        print(f"⏰ {datetime.now().strftime('%A, %B %d, %Y at %I:%M %p')}\n")

        start_time = time.time()

        try:
            # 1. Collect market data
            print("📊 Step 1: Collecting market data...")
            market_data = self.collector.collect_daily_data()

            if not market_data or 'tickers' not in market_data:
                print("❌ Failed to collect market data")
                return {'status': 'error', 'message': 'Data collection failed'}

            # 2. Get current positions
            print("\n💼 Step 2: Loading current positions...")
            current_positions = self.logger.get_open_positions()
            print(f"   Open positions: {len(current_positions)}")

            # Update positions with current prices
            for pos in current_positions:
                ticker_data = market_data['tickers'].get(pos['ticker'], {})
                if ticker_data:
                    current_price = ticker_data.get('price', 0)
                    pos['current_underlying_price'] = current_price

                    # Estimate current option price (simplified)
                    # In reality, you'd fetch actual option prices
                    distance_to_strike = abs(current_price - pos['strike']) / pos['strike']
                    time_decay_factor = max(0.1, pos['days_to_expiration'] / 30)

                    if pos['option_type'] == 'PUT':
                        if current_price > pos['strike']:
                            # OTM put losing value
                            pos['current_option_price'] = pos['premium'] / 100 / pos['contracts'] * time_decay_factor * 0.5
                        else:
                            # ITM put gaining value
                            intrinsic = (pos['strike'] - current_price) * 100
                            pos['current_option_price'] = intrinsic + (pos['premium'] / pos['contracts'] * 0.3)
                    else:
                        pos['current_option_price'] = pos['premium'] / 100 / pos['contracts'] * time_decay_factor

                    # Calculate current P&L
                    pnl_per_contract = pos['premium'] / pos['contracts'] - (pos['current_option_price'] * 100)
                    pos['current_pnl'] = pnl_per_contract * pos['contracts']
                    pos['unrealized_pnl_pct'] = (pos['current_pnl'] / pos['premium'] * 100) if pos['premium'] > 0 else 0

            # 3. Claude analysis
            print("\n🤖 Step 3: Running Claude AI analysis...")
            analysis = self.analyzer.analyze_market(market_data, current_positions)

            # 4. Strategy engine recommendations
            print("\n🎯 Step 4: Finding trade opportunities...")

            # Calculate available capital
            used_capital = sum(
                pos['strike'] * 100 * pos['contracts']
                for pos in current_positions
            )
            available_capital = config.trading.total_capital - used_capital

            opportunities = self.strategy.find_trade_opportunities(
                market_data,
                current_positions,
                available_capital
            )

            # 5. ML predictions for opportunities
            print("\n🔮 Step 5: Running ML predictions...")
            for opp in opportunities:
                trade_features = {
                    'vix_entry': market_data.get('vix_level', 15),
                    'rsi_entry': market_data['tickers'].get(opp.ticker, {}).get('indicators', {}).get('rsi_14', 50),
                    'strike': opp.strike,
                    'underlying_price_entry': market_data['tickers'].get(opp.ticker, {}).get('price', 0),
                    'strategy': opp.strategy_name,
                    'regime_entry': analysis.regime.regime,
                    'entry_date': date.today(),
                    'expiration': opp.expiration,
                    'ticker': opp.ticker
                }

                ml_pred, ml_conf = self.ml_model.predict(trade_features)
                opp.ml_prediction = ml_pred
                opp.ml_confidence = ml_conf

            # 6. Compile briefing
            elapsed = time.time() - start_time

            briefing = {
                'status': 'success',
                'timestamp': datetime.now(),
                'market_data': market_data,
                'analysis': analysis,
                'opportunities': opportunities,
                'current_positions': current_positions,
                'available_capital': available_capital,
                'elapsed_time': elapsed
            }

            # 7. Save to database
            self.logger.save_claude_analysis(
                date.today(),
                'morning_briefing',
                analysis.regime.regime,
                analysis.regime.confidence,
                [{'ticker': t.ticker, 'strategy': t.strategy, 'strike': t.strike} for t in analysis.trades],
                analysis.raw_response,
                self.analyzer.total_input_tokens + self.analyzer.total_output_tokens
            )

            # 8. Print summary
            self._print_briefing_summary(briefing)

            return briefing

        except Exception as e:
            print(f"\n❌ Error in morning briefing: {e}")
            import traceback
            traceback.print_exc()
            return {'status': 'error', 'message': str(e)}

    def position_monitor(self) -> Dict:
        """
        Monitor current positions

        Called every 30 minutes during market hours
        """
        print("\n" + "="*60)
        print("👀 POSITION MONITOR")
        print("="*60)
        print(f"⏰ {datetime.now().strftime('%I:%M %p')}\n")

        try:
            # Get positions
            positions = self.logger.get_open_positions()

            if not positions:
                print("ℹ️  No open positions to monitor")
                return {'status': 'success', 'positions': [], 'actions': []}

            # Update with current prices
            market_data = self.collector.collect_daily_data()

            for pos in positions:
                ticker_data = market_data['tickers'].get(pos['ticker'], {})
                if ticker_data:
                    pos['current_underlying_price'] = ticker_data.get('price', 0)

            # Claude position review
            recommendations = self.analyzer.monitor_positions(positions)

            # Strategy engine check
            actions = []
            for pos in positions:
                current_price = pos.get('current_underlying_price', 0)
                action, reasoning = self.strategy.check_position_exit(pos, current_price)

                if action != 'HOLD':
                    actions.append({
                        'trade_id': pos['trade_id'],
                        'ticker': pos['ticker'],
                        'action': action,
                        'reasoning': reasoning
                    })

            # Print summary
            print(f"📊 Monitoring {len(positions)} positions:\n")

            for pos in positions:
                print(f"  {pos['ticker']} ${pos['strike']:.0f} {pos['option_type']} "
                      f"(Exp: {pos['expiration']})")
                print(f"    Entry: ${pos['premium']:.2f}, "
                      f"Current P&L: ${pos.get('current_pnl', 0):+.2f}, "
                      f"DTE: {pos['days_to_expiration']}")

            if actions:
                print(f"\n⚡ Recommended Actions:")
                for action in actions:
                    print(f"  {action['ticker']}: {action['action']}")
                    print(f"    Reason: {action['reasoning']}")

            return {
                'status': 'success',
                'timestamp': datetime.now(),
                'positions': positions,
                'recommendations': recommendations,
                'actions': actions
            }

        except Exception as e:
            print(f"\n❌ Error in position monitor: {e}")
            return {'status': 'error', 'message': str(e)}

    def evening_review(self) -> Dict:
        """
        End-of-day review

        Called at 4:30 PM after market close
        """
        print("\n" + "="*60)
        print("🌙 EVENING REVIEW")
        print("="*60)
        print(f"⏰ {datetime.now().strftime('%A, %B %d, %Y at %I:%M %p')}\n")

        try:
            # Collect today's data
            today = date.today()

            # Get all activity today
            trades_df = self.logger.get_trade_history(days=1)

            trades_opened = len(trades_df[trades_df['entry_date'] == str(today)])
            trades_closed = len(trades_df[trades_df['exit_date'] == str(today)])

            closed_today = trades_df[trades_df['exit_date'] == str(today)]
            daily_pnl = closed_today['profit_loss'].sum() if not closed_today.empty else 0

            # Get open positions
            open_positions = self.logger.get_open_positions()

            # Prepare data for Claude
            daily_data = {
                'date': today,
                'trades_executed': trades_opened,
                'positions_closed': trades_closed,
                'daily_pnl': daily_pnl,
                'open_positions': open_positions,
                'closed_trades': closed_today.to_dict('records') if not closed_today.empty else []
            }

            # Claude evening review
            print("🤖 Running Claude analysis...")
            review = self.analyzer.evening_review(daily_data)

            # Performance metrics
            metrics = self.logger.get_performance_metrics(days=7)

            # Print summary
            print("\n📊 TODAY'S SUMMARY:")
            print(f"  Trades Opened: {trades_opened}")
            print(f"  Trades Closed: {trades_closed}")
            print(f"  Daily P&L: ${daily_pnl:+,.2f}")
            print(f"  Open Positions: {len(open_positions)}")

            print("\n📈 WEEKLY PERFORMANCE:")
            print(f"  Total Trades: {metrics['total_trades']}")
            print(f"  Win Rate: {metrics['win_rate']:.1f}%")
            print(f"  Total P&L: ${metrics['total_pnl']:+,.2f}")

            print(f"\n🎯 CLAUDE'S ASSESSMENT:")
            print(f"  Grade: {review.get('performance_grade', 'N/A')}")
            print(f"  Overnight Risk: {review.get('overnight_risk', 'UNKNOWN')}")

            if review.get('key_learnings'):
                print("\n💡 KEY LEARNINGS:")
                for learning in review['key_learnings']:
                    print(f"  • {learning}")

            return {
                'status': 'success',
                'timestamp': datetime.now(),
                'daily_data': daily_data,
                'review': review,
                'metrics': metrics
            }

        except Exception as e:
            print(f"\n❌ Error in evening review: {e}")
            return {'status': 'error', 'message': str(e)}

    def _print_briefing_summary(self, briefing: Dict):
        """Print formatted morning briefing summary"""

        print("\n" + "="*60)
        print("📋 MORNING BRIEFING SUMMARY")
        print("="*60)

        # Market overview
        market_data = briefing['market_data']
        spy_data = market_data['tickers'].get('SPY', {})
        vix_data = market_data['tickers'].get('VIX', {})

        print(f"\n📊 MARKET OVERVIEW:")
        print(f"  SPY: ${spy_data.get('price', 0):.2f} ({spy_data.get('price_change', 0):+.2f}%)")
        print(f"  VIX: {vix_data.get('price', 0):.2f} ({vix_data.get('price_change', 0):+.2f}%)")
        print(f"  Volatility Regime: {market_data.get('volatility_regime', 'UNKNOWN')}")

        # Claude analysis
        analysis = briefing['analysis']
        print(f"\n🤖 CLAUDE ANALYSIS:")
        print(f"  Market Regime: {analysis.regime.regime}")
        print(f"  Confidence: {analysis.regime.confidence:.0%}")
        print(f"  Recommended Strategy: {analysis.regime.recommended_strategy}")

        # Trade opportunities
        opportunities = briefing['opportunities']
        print(f"\n🎯 TRADE OPPORTUNITIES ({len(opportunities)}):")

        if not opportunities:
            print("  No high-probability setups found today")
        else:
            for i, opp in enumerate(opportunities[:3], 1):  # Show top 3
                print(f"\n  {i}. {opp.ticker} {opp.strategy_name.upper()}")
                print(f"     Strike: ${opp.strike:.0f}")
                print(f"     Expiration: {opp.expiration}")
                print(f"     Premium: ${opp.expected_premium:.0f}")
                print(f"     Max Risk: ${opp.max_risk:.0f}")
                print(f"     Contracts: {opp.position_sizing.contracts}")
                print(f"     Strategy Confidence: {opp.confidence:.0%}")
                if hasattr(opp, 'ml_prediction'):
                    print(f"     ML Win Probability: {opp.ml_prediction:.0%}")

        # Current positions
        positions = briefing['current_positions']
        print(f"\n💼 CURRENT POSITIONS ({len(positions)}):")

        if not positions:
            print("  No open positions")
        else:
            total_pnl = sum(p.get('current_pnl', 0) for p in positions)
            print(f"  Total Unrealized P&L: ${total_pnl:+,.2f}\n")

            for pos in positions:
                print(f"  • {pos['ticker']} ${pos['strike']:.0f} {pos['option_type']} "
                      f"(Exp: {pos['expiration']})")
                print(f"    P&L: ${pos.get('current_pnl', 0):+.2f} "
                      f"({pos.get('unrealized_pnl_pct', 0):+.1f}%), "
                      f"DTE: {pos['days_to_expiration']}")

        # Account summary
        print(f"\n💰 ACCOUNT SUMMARY:")
        print(f"  Total Capital: ${config.trading.total_capital:,.0f}")
        print(f"  Available: ${briefing['available_capital']:,.0f}")
        print(f"  Open Positions: {len(positions)}/{config.trading.max_positions}")

        # Action items
        if analysis.action_items:
            print(f"\n📝 TODAY'S ACTION ITEMS:")
            for item in analysis.action_items:
                print(f"  • {item}")

        # Elapsed time
        print(f"\n⏱️  Analysis completed in {briefing['elapsed_time']:.1f} seconds")
        print("="*60 + "\n")


if __name__ == "__main__":
    # Test daily routine
    print("\n🧪 Testing Daily Routine\n")

    routine = DailyRoutine()

    # Test morning briefing (if API key set)
    if config.api.anthropic_api_key:
        print("Running morning briefing test...\n")
        briefing = routine.morning_briefing()

        if briefing['status'] == 'success':
            print("\n✅ Morning briefing completed successfully!")
        else:
            print(f"\n❌ Morning briefing failed: {briefing.get('message', 'Unknown error')}")
    else:
        print("⚠️  Skipping API tests (no API key set)")
        print("   Set ANTHROPIC_API_KEY to test full functionality")

    print("\n✅ Daily routine tests complete!")
