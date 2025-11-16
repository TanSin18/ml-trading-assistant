#!/usr/bin/env python3
"""
Daily Scheduler for ML Trading Assistant

Runs trading routines at scheduled times:
- 6:00 AM EST: Morning briefing
- 9:25 AM EST: Trade scanner
- 9:30, 10:00, 11:00, 12:00, 1:00, 2:00, 3:00 PM: Position monitor
- 4:30 PM EST: Evening review

Usage:
    python scripts/daily_scheduler.py

For production deployment (Railway, Heroku):
    Set as the main process in Procfile
"""

import schedule
import time
from datetime import datetime
import pytz
import subprocess
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from trading_system.config import config

# Eastern Time Zone
EST = pytz.timezone('America/New_York')


def run_command(command: str):
    """Run a main.py command"""
    print(f"\n{'='*70}")
    print(f"Running: {command}")
    print(f"Time: {datetime.now(EST).strftime('%Y-%m-%d %H:%M:%S %Z')}")
    print(f"{'='*70}\n")

    try:
        result = subprocess.run(
            ['python', 'main.py', command],
            capture_output=True,
            text=True,
            timeout=600  # 10 minute timeout
        )

        print(result.stdout)

        if result.returncode != 0:
            print(f"Error running {command}:")
            print(result.stderr)
        else:
            print(f"✓ {command} completed successfully")

    except subprocess.TimeoutExpired:
        print(f"✗ {command} timed out after 10 minutes")
    except Exception as e:
        print(f"✗ Error running {command}: {e}")


def morning_briefing():
    """6:00 AM - Morning market analysis"""
    run_command('morning')


def trade_scanner():
    """9:25 AM - Find trade opportunities"""
    run_command('scan')


def position_monitor():
    """Every hour during market - Monitor positions"""
    # Only run during market hours (9:30 AM - 4:00 PM EST)
    now = datetime.now(EST)
    if now.weekday() < 5:  # Monday-Friday
        if 9 <= now.hour < 16:
            run_command('monitor')


def evening_review():
    """4:30 PM - End of day review"""
    run_command('review')


def weekly_model_training():
    """Sunday evening - Retrain ML model"""
    run_command('train')


def is_market_day():
    """Check if today is a market day (weekday)"""
    now = datetime.now(EST)
    return now.weekday() < 5  # Monday = 0, Friday = 4


def setup_schedule():
    """Set up the daily schedule"""
    print("\n" + "="*70)
    print(" "*15 + "ML TRADING ASSISTANT SCHEDULER")
    print("="*70)
    print(f"\nTimezone: {EST}")
    print(f"Current time: {datetime.now(EST).strftime('%Y-%m-%d %H:%M:%S %Z')}\n")

    print("Scheduled jobs:")
    print("  • 6:00 AM EST  → Morning briefing")
    print("  • 9:25 AM EST  → Trade scanner")
    print("  • Hourly 9-4   → Position monitor")
    print("  • 4:30 PM EST  → Evening review")
    print("  • Sunday 8 PM  → ML model training")
    print("\nWaiting for scheduled times...\n")
    print("="*70 + "\n")

    # Morning briefing (6:00 AM EST, Monday-Friday)
    schedule.every().monday.at("06:00").do(morning_briefing)
    schedule.every().tuesday.at("06:00").do(morning_briefing)
    schedule.every().wednesday.at("06:00").do(morning_briefing)
    schedule.every().thursday.at("06:00").do(morning_briefing)
    schedule.every().friday.at("06:00").do(morning_briefing)

    # Trade scanner (9:25 AM EST, Monday-Friday)
    schedule.every().monday.at("09:25").do(trade_scanner)
    schedule.every().tuesday.at("09:25").do(trade_scanner)
    schedule.every().wednesday.at("09:25").do(trade_scanner)
    schedule.every().thursday.at("09:25").do(trade_scanner)
    schedule.every().friday.at("09:25").do(trade_scanner)

    # Position monitoring (hourly during market hours)
    for hour in [9, 10, 11, 12, 13, 14, 15]:
        time_str = f"{hour:02d}:30"
        schedule.every().monday.at(time_str).do(position_monitor)
        schedule.every().tuesday.at(time_str).do(position_monitor)
        schedule.every().wednesday.at(time_str).do(position_monitor)
        schedule.every().thursday.at(time_str).do(position_monitor)
        schedule.every().friday.at(time_str).do(position_monitor)

    # Evening review (4:30 PM EST, Monday-Friday)
    schedule.every().monday.at("16:30").do(evening_review)
    schedule.every().tuesday.at("16:30").do(evening_review)
    schedule.every().wednesday.at("16:30").do(evening_review)
    schedule.every().thursday.at("16:30").do(evening_review)
    schedule.every().friday.at("16:30").do(evening_review)

    # Weekly ML training (Sunday 8:00 PM EST)
    schedule.every().sunday.at("20:00").do(weekly_model_training)


def main():
    """Main scheduler loop"""
    setup_schedule()

    try:
        while True:
            schedule.run_pending()
            time.sleep(60)  # Check every minute
    except KeyboardInterrupt:
        print("\n\n✓ Scheduler stopped by user")
        sys.exit(0)
    except Exception as e:
        print(f"\n✗ Scheduler error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
