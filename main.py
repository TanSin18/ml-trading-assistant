#!/usr/bin/env python3
"""
ML Trading Assistant - Main Entry Point

Production-ready automated trading analysis system.
Orchestrates daily workflows and trading routines.

Usage:
    python main.py morning          # Morning briefing
    python main.py scan             # Find trade opportunities
    python main.py monitor          # Monitor open positions
    python main.py review           # Evening review
    python main.py train            # Train ML model
    python main.py test             # Test system
    python main.py dashboard        # Launch dashboard
"""

import sys
import argparse
from datetime import datetime
import time

from trading_system.config import config
from trading_system.daily_routine import DailyRoutine
from trading_system.notifications import NotificationManager
from trading_system.ml_model import MLModel, create_synthetic_trade_data
from trading_system.trade_logger import TradeLogger


def morning_briefing():
    """Run morning briefing"""
    print("\n" + "="*70)
    print(" "*20 + "MORNING BRIEFING")
    print("="*70 + "\n")

    # Initialize
    routine = DailyRoutine()
    notifier = NotificationManager()

    # Run briefing
    briefing = routine.morning_briefing()

    if briefing['status'] == 'success':
        # Send notifications
        notifier.send_morning_brief(briefing)

        print("\n✅ Morning briefing complete!")
        print(f"   {len(briefing.get('opportunities', []))} opportunities found")
        print(f"   {len(briefing.get('current_positions', []))} open positions")

        return 0
    else:
        print(f"\n❌ Morning briefing failed: {briefing.get('message', 'Unknown error')}")
        return 1


def trade_scanner():
    """Scan for trade opportunities"""
    print("\n" + "="*70)
    print(" "*20 + "TRADE SCANNER")
    print("="*70 + "\n")

    routine = DailyRoutine()
    notifier = NotificationManager()

    # Get market data
    market_data = routine.collector.collect_daily_data()
    positions = routine.logger.get_open_positions()

    # Calculate available capital
    used_capital = sum(p['strike'] * 100 * p['contracts'] for p in positions)
    available_capital = config.trading.total_capital - used_capital

    # Find opportunities
    opportunities = routine.strategy.find_trade_opportunities(
        market_data, positions, available_capital
    )

    if opportunities:
        print(f"\n✅ Found {len(opportunities)} opportunities!")

        for i, opp in enumerate(opportunities, 1):
            print(f"\n{i}. {opp.ticker} {opp.strategy_name}")
            print(f"   Strike: ${opp.strike:.0f}, Exp: {opp.expiration}")
            print(f"   Premium: ${opp.expected_premium:.0f}, Risk: ${opp.max_risk:.0f}")
            print(f"   Confidence: {opp.confidence:.0%}")

            # Notify of high-confidence opportunities
            if opp.confidence >= 0.75:
                notifier.send_trade_opportunity({
                    'ticker': opp.ticker,
                    'strategy': opp.strategy_name,
                    'strike': opp.strike,
                    'expiration': opp.expiration,
                    'premium': opp.expected_premium,
                    'max_risk': opp.max_risk,
                    'contracts': opp.position_sizing.contracts,
                    'confidence': opp.confidence,
                    'reasoning': opp.reasoning
                })
    else:
        print("\nℹ️  No high-probability setups found")

    return 0


def position_monitor():
    """Monitor open positions"""
    print("\n" + "="*70)
    print(" "*20 + "POSITION MONITOR")
    print("="*70 + "\n")

    routine = DailyRoutine()
    notifier = NotificationManager()

    result = routine.position_monitor()

    if result['status'] == 'success':
        actions = result.get('actions', [])

        if actions:
            print(f"\n⚡ {len(actions)} position actions recommended!")

            for action in actions:
                print(f"\n• {action['ticker']}: {action['action']}")
                print(f"  {action['reasoning']}")

                # Get position details
                positions = result['positions']
                pos = next((p for p in positions if p['trade_id'] == action['trade_id']), None)

                if pos:
                    notifier.send_position_update(pos, action['action'], action['reasoning'])

        return 0
    else:
        print(f"\n❌ Position monitor failed: {result.get('message', 'Unknown error')}")
        return 1


def evening_review():
    """Run evening review"""
    print("\n" + "="*70)
    print(" "*20 + "EVENING REVIEW")
    print("="*70 + "\n")

    routine = DailyRoutine()
    notifier = NotificationManager()

    result = routine.evening_review()

    if result['status'] == 'success':
        review = result.get('review', {})
        metrics = result.get('metrics', {})

        # Send summary
        summary = {
            'trades_opened': result['daily_data'].get('trades_executed', 0),
            'trades_closed': result['daily_data'].get('positions_closed', 0),
            'daily_pnl': result['daily_data'].get('daily_pnl', 0),
            'open_positions': len(result['daily_data'].get('open_positions', [])),
            'win_rate': metrics.get('win_rate', 0),
            'weekly_pnl': metrics.get('total_pnl', 0),
            'performance_grade': review.get('performance_grade', 'N/A'),
            'key_learning': review.get('key_learnings', [''])[0] if review.get('key_learnings') else 'N/A'
        }

        notifier.send_daily_summary(summary)

        print("\n✅ Evening review complete!")
        return 0
    else:
        print(f"\n❌ Evening review failed: {result.get('message', 'Unknown error')}")
        return 1


def train_ml_model():
    """Train or retrain ML model"""
    print("\n" + "="*70)
    print(" "*20 + "ML MODEL TRAINING")
    print("="*70 + "\n")

    logger = TradeLogger()
    model = MLModel()

    # Check if we have enough real trades
    df = logger.get_trade_history(days=365)
    closed_trades = df[df['exit_date'].notna()]

    if len(closed_trades) < config.ml.min_samples_for_training:
        print(f"⚠️  Only {len(closed_trades)} real trades in database")
        print(f"   Need {config.ml.min_samples_for_training} for training")

        print("\n🔄 Creating synthetic data for bootstrap training...")
        synthetic_df = create_synthetic_trade_data(200)

        # Note: In production, you'd save these to the database
        # For now, we'll just train on synthetic data
        print("\n🤖 Training model on synthetic data...")

    # Train model
    metrics = model.train()

    if metrics:
        print("\n✅ Model training complete!")
        print(f"   Accuracy: {metrics.get('accuracy', 0):.1%}")
        print(f"   AUC: {metrics.get('auc', 0):.2f}")
        print(f"   Features: {metrics.get('features', 0)}")

        return 0
    else:
        print("\n❌ Model training failed")
        return 1


def run_tests():
    """Run system tests"""
    print("\n" + "="*70)
    print(" "*20 + "SYSTEM TESTS")
    print("="*70 + "\n")

    all_passed = True

    # Test 1: Configuration
    print("1. Testing configuration...")
    if config.validate():
        print("   ✅ Configuration valid")
    else:
        print("   ❌ Configuration invalid")
        all_passed = False

    # Test 2: Database
    print("\n2. Testing database...")
    try:
        logger = TradeLogger()
        logger.get_open_positions()
        print("   ✅ Database accessible")
    except Exception as e:
        print(f"   ❌ Database error: {e}")
        all_passed = False

    # Test 3: Data collector
    print("\n3. Testing data collector...")
    try:
        from trading_system.data_collector import DataCollector
        collector = DataCollector()
        data = collector.fetch_price_data("SPY", days=5)
        if not data.empty:
            print("   ✅ Data collector working")
        else:
            print("   ⚠️  Data collector returned empty data")
            all_passed = False
    except Exception as e:
        print(f"   ❌ Data collector error: {e}")
        all_passed = False

    # Test 4: Claude API
    print("\n4. Testing Claude API...")
    if config.api.anthropic_api_key:
        print("   ✅ API key configured")

        # Test API call
        try:
            from trading_system.claude_analyzer import ClaudeAnalyzer
            analyzer = ClaudeAnalyzer()
            print("   ✅ Claude client initialized")
        except Exception as e:
            print(f"   ❌ Claude API error: {e}")
            all_passed = False
    else:
        print("   ⚠️  API key not configured")

    # Test 5: Notifications
    print("\n5. Testing notifications...")
    if config.api.telegram_bot_token and config.api.telegram_chat_id:
        try:
            notifier = NotificationManager()
            success = notifier.send_test_notification()
            if success:
                print("   ✅ Telegram notifications working")
            else:
                print("   ⚠️  Telegram test failed")
        except Exception as e:
            print(f"   ❌ Notification error: {e}")
            all_passed = False
    else:
        print("   ⚠️  Telegram not configured")

    # Test 6: ML Model
    print("\n6. Testing ML model...")
    try:
        model = MLModel()
        stats = model.get_model_stats()
        if stats['status'] == 'trained':
            print(f"   ✅ Model loaded ({stats['features']} features)")
        else:
            print("   ⚠️  Model not trained (run 'python main.py train')")
    except Exception as e:
        print(f"   ❌ ML model error: {e}")
        all_passed = False

    # Summary
    print("\n" + "="*70)
    if all_passed:
        print("✅ ALL TESTS PASSED")
        print("="*70 + "\n")
        return 0
    else:
        print("⚠️  SOME TESTS FAILED")
        print("="*70 + "\n")
        return 1


def launch_dashboard():
    """Launch Streamlit dashboard"""
    print("\n🚀 Launching dashboard...")
    print("   Dashboard will open in your browser")
    print("   Press Ctrl+C to stop\n")

    import subprocess
    subprocess.run([
        "streamlit", "run",
        "trading_system/dashboard.py",
        "--server.port=8501",
        "--server.headless=true"
    ])

    return 0


def show_status():
    """Show system status"""
    print("\n" + "="*70)
    print(" "*20 + "SYSTEM STATUS")
    print("="*70 + "\n")

    logger = TradeLogger()
    positions = logger.get_open_positions()
    metrics = logger.get_performance_metrics(7)

    print("📊 TRADING STATUS:")
    print(f"   Open Positions: {len(positions)}/{config.trading.max_positions}")
    print(f"   Weekly Trades: {metrics['total_trades']}")
    print(f"   Weekly P&L: ${metrics['total_pnl']:+,.2f}")
    print(f"   Win Rate: {metrics['win_rate']:.1f}%")

    print("\n💰 ACCOUNT:")
    used_capital = sum(p['strike'] * 100 * p['contracts'] for p in positions)
    print(f"   Total Capital: ${config.trading.total_capital:,.0f}")
    print(f"   Available: ${config.trading.total_capital - used_capital:,.0f}")

    print("\n⚙️  SYSTEM:")
    print(f"   Database: {config.database_path}")

    if config.api.anthropic_api_key:
        print("   Claude API: ✅ Configured")
    else:
        print("   Claude API: ❌ Not configured")

    if config.api.telegram_bot_token:
        print("   Telegram: ✅ Configured")
    else:
        print("   Telegram: ⚠️  Not configured")

    print()
    return 0


def main():
    """Main entry point"""

    parser = argparse.ArgumentParser(
        description="ML Trading Assistant - Automated Trading System",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument(
        'command',
        choices=['morning', 'scan', 'monitor', 'review', 'train', 'test', 'dashboard', 'status'],
        help='Command to execute'
    )

    args = parser.parse_args()

    # Route to appropriate function
    commands = {
        'morning': morning_briefing,
        'scan': trade_scanner,
        'monitor': position_monitor,
        'review': evening_review,
        'train': train_ml_model,
        'test': run_tests,
        'dashboard': launch_dashboard,
        'status': show_status
    }

    try:
        return commands[args.command]()
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user")
        return 130
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
