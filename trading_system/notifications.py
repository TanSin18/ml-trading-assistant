"""
Notification system for sending alerts via Telegram and email.
Keeps you informed of market conditions, trade opportunities, and position updates.
"""

import requests
from typing import Dict, List, Optional
from datetime import datetime
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from trading_system.config import config


class TelegramNotifier:
    """Send notifications via Telegram bot"""

    def __init__(self):
        self.bot_token = config.api.telegram_bot_token
        self.chat_id = config.api.telegram_chat_id
        self.base_url = f"https://api.telegram.org/bot{self.bot_token}"

    def send_message(self, message: str, parse_mode: str = "Markdown") -> bool:
        """
        Send a message via Telegram

        Args:
            message: Message text (supports Markdown)
            parse_mode: "Markdown" or "HTML"

        Returns:
            True if sent successfully
        """
        if not self.bot_token or not self.chat_id:
            print("⚠️  Telegram not configured (missing token or chat_id)")
            return False

        try:
            url = f"{self.base_url}/sendMessage"
            data = {
                "chat_id": self.chat_id,
                "text": message,
                "parse_mode": parse_mode
            }

            response = requests.post(url, json=data, timeout=10)

            if response.status_code == 200:
                print("✅ Telegram message sent")
                return True
            else:
                print(f"❌ Telegram error: {response.status_code} - {response.text}")
                return False

        except Exception as e:
            print(f"❌ Telegram error: {e}")
            return False

    def send_morning_brief(self, briefing: Dict) -> bool:
        """Send morning briefing summary"""

        analysis = briefing.get('analysis')
        opportunities = briefing.get('opportunities', [])
        positions = briefing.get('current_positions', [])
        market_data = briefing.get('market_data', {})

        spy_data = market_data.get('tickers', {}).get('SPY', {})
        vix_data = market_data.get('tickers', {}).get('VIX', {})

        message = f"""🌅 *MORNING BRIEFING*
{datetime.now().strftime('%A, %B %d, %Y')}

📊 *MARKET OVERVIEW*
SPY: ${spy_data.get('price', 0):.2f} ({spy_data.get('price_change', 0):+.2f}%)
VIX: {vix_data.get('price', 0):.2f} ({vix_data.get('price_change', 0):+.2f}%)
Regime: {market_data.get('volatility_regime', 'UNKNOWN')}

🤖 *CLAUDE ANALYSIS*
Market Regime: {analysis.regime.regime}
Confidence: {analysis.regime.confidence:.0%}
Strategy: {analysis.regime.recommended_strategy}
"""

        if opportunities:
            message += f"\n🎯 *TRADE OPPORTUNITIES* ({len(opportunities)})\n"
            for i, opp in enumerate(opportunities[:3], 1):
                ml_info = ""
                if hasattr(opp, 'ml_prediction'):
                    ml_info = f" | ML: {opp.ml_prediction:.0%}"

                message += f"\n{i}. *{opp.ticker}* {opp.strategy_name}\n"
                message += f"   Strike: ${opp.strike:.0f} | Exp: {opp.expiration}\n"
                message += f"   Premium: ${opp.expected_premium:.0f} | Risk: ${opp.max_risk:.0f}\n"
                message += f"   Conf: {opp.confidence:.0%}{ml_info}\n"
        else:
            message += "\n⚠️ *No high-probability setups today*\n"

        if positions:
            total_pnl = sum(p.get('current_pnl', 0) for p in positions)
            message += f"\n💼 *CURRENT POSITIONS* ({len(positions)})\n"
            message += f"Total P&L: ${total_pnl:+,.2f}\n"

            for pos in positions[:5]:  # Show up to 5
                message += f"• {pos['ticker']} ${pos['strike']:.0f} {pos['option_type']}: "
                message += f"${pos.get('current_pnl', 0):+.2f} ({pos.get('unrealized_pnl_pct', 0):+.0f}%)\n"

        if analysis.action_items:
            message += "\n📝 *ACTION ITEMS*\n"
            for item in analysis.action_items[:5]:
                message += f"• {item}\n"

        return self.send_message(message)

    def send_trade_alert(self, opportunity: Dict) -> bool:
        """Send alert for a specific trade opportunity"""

        message = f"""🎯 *TRADE OPPORTUNITY*

*{opportunity.get('ticker')}* {opportunity.get('strategy', '').upper()}

📌 Details:
Strike: ${opportunity.get('strike', 0):.0f}
Expiration: {opportunity.get('expiration', 'N/A')}
Premium: ${opportunity.get('premium', 0):.0f}
Max Risk: ${opportunity.get('max_risk', 0):.0f}
Contracts: {opportunity.get('contracts', 0)}

📊 Analysis:
Confidence: {opportunity.get('confidence', 0):.0%}
Win Probability: {opportunity.get('ml_prediction', 0):.0%}

💡 {opportunity.get('reasoning', 'No reasoning provided')}
"""

        return self.send_message(message)

    def send_position_alert(self, position: Dict, action: str, reasoning: str) -> bool:
        """Send alert for position action"""

        emoji_map = {
            'CLOSE_PROFIT': '✅',
            'CLOSE_LOSS': '❌',
            'ADJUST': '⚠️',
            'ROLL': '🔄'
        }

        emoji = emoji_map.get(action, '📊')

        message = f"""{emoji} *POSITION ALERT*

*{position.get('ticker')} ${position.get('strike', 0):.0f} {position.get('option_type')}*

Action: *{action}*
Reason: {reasoning}

Current P&L: ${position.get('current_pnl', 0):+.2f}
Entry: ${position.get('premium', 0):.2f}
DTE: {position.get('days_to_expiration', 0)} days
"""

        return self.send_message(message)

    def send_daily_summary(self, summary: Dict) -> bool:
        """Send end-of-day summary"""

        message = f"""🌙 *DAILY SUMMARY*
{datetime.now().strftime('%A, %B %d, %Y')}

📊 *TODAY'S ACTIVITY*
Trades Opened: {summary.get('trades_opened', 0)}
Trades Closed: {summary.get('trades_closed', 0)}
Daily P&L: ${summary.get('daily_pnl', 0):+,.2f}

📈 *WEEKLY PERFORMANCE*
Win Rate: {summary.get('win_rate', 0):.1f}%
Weekly P&L: ${summary.get('weekly_pnl', 0):+,.2f}

💼 *OPEN POSITIONS*
Count: {summary.get('open_positions', 0)}
Total Risk: ${summary.get('total_risk', 0):,.2f}

🎯 *CLAUDE'S GRADE*
{summary.get('performance_grade', 'N/A')}

💡 *KEY LEARNING*
{summary.get('key_learning', 'Review full analysis for insights')}
"""

        return self.send_message(message)


class EmailNotifier:
    """Send notifications via email (backup/alternative to Telegram)"""

    def __init__(self):
        self.smtp_server = "smtp.gmail.com"  # Configure as needed
        self.smtp_port = 587
        self.sender_email = ""  # Set via environment variable
        self.sender_password = ""  # Set via environment variable
        self.recipient_email = ""  # Set via environment variable

    def send_email(self, subject: str, body: str, html: bool = False) -> bool:
        """Send an email"""

        if not all([self.sender_email, self.sender_password, self.recipient_email]):
            print("⚠️  Email not configured")
            return False

        try:
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = self.sender_email
            msg['To'] = self.recipient_email

            if html:
                part = MIMEText(body, 'html')
            else:
                part = MIMEText(body, 'plain')

            msg.attach(part)

            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.sender_email, self.sender_password)
                server.send_message(msg)

            print("✅ Email sent")
            return True

        except Exception as e:
            print(f"❌ Email error: {e}")
            return False


class NotificationManager:
    """Manages all notifications"""

    def __init__(self):
        self.telegram = TelegramNotifier()
        self.email = EmailNotifier()
        self.notification_config = config.notifications

    def send_morning_brief(self, briefing: Dict):
        """Send morning briefing via configured channels"""

        if self.notification_config.send_morning_brief:
            print("📤 Sending morning briefing...")
            self.telegram.send_morning_brief(briefing)

    def send_trade_opportunity(self, opportunity: Dict):
        """Notify of trade opportunity"""

        if self.notification_config.send_trade_alerts:
            print("📤 Sending trade alert...")
            self.telegram.send_trade_alert(opportunity)

    def send_position_update(self, position: Dict, action: str, reasoning: str):
        """Notify of position action"""

        if self.notification_config.send_position_updates:
            print("📤 Sending position alert...")
            self.telegram.send_position_alert(position, action, reasoning)

    def send_daily_summary(self, summary: Dict):
        """Send daily summary"""

        if self.notification_config.send_daily_summary:
            print("📤 Sending daily summary...")
            self.telegram.send_daily_summary(summary)

    def send_test_notification(self) -> bool:
        """Send test notification to verify setup"""

        message = f"""✅ *Trading System Test*

Your trading notification system is configured and working!

Time: {datetime.now().strftime('%I:%M %p')}
Date: {datetime.now().strftime('%B %d, %Y')}

You will receive:
• Morning briefings (6:00 AM)
• Trade opportunities (as found)
• Position alerts (as needed)
• Daily summaries (4:30 PM)

Happy trading! 📈
"""

        return self.telegram.send_message(message)


if __name__ == "__main__":
    # Test notifications
    print("\n🧪 Testing Notification System\n")

    manager = NotificationManager()

    # Test Telegram
    if config.api.telegram_bot_token and config.api.telegram_chat_id:
        print("Sending test notification to Telegram...")
        success = manager.send_test_notification()

        if success:
            print("✅ Telegram notification test successful!")
            print("   Check your Telegram for the test message")
        else:
            print("❌ Telegram notification test failed")
            print("   Check your bot token and chat ID")

        # Test morning brief format
        print("\nTesting morning brief format...")

        mock_briefing = {
            'market_data': {
                'volatility_regime': 'LOW_VOL',
                'tickers': {
                    'SPY': {'price': 455.32, 'price_change': 0.4},
                    'VIX': {'price': 13.5, 'price_change': -2.1}
                }
            },
            'analysis': type('obj', (object,), {
                'regime': type('obj', (object,), {
                    'regime': 'BULLISH_TRENDING',
                    'confidence': 0.85,
                    'recommended_strategy': 'cash_secured_put'
                })(),
                'action_items': ['Review SPY puts', 'Monitor VIX levels']
            })(),
            'opportunities': [],
            'current_positions': []
        }

        manager.send_morning_brief(mock_briefing)

    else:
        print("⚠️  Telegram not configured")
        print("   To enable:")
        print("   1. Create a Telegram bot via @BotFather")
        print("   2. Get your chat ID from @userinfobot")
        print("   3. Set environment variables:")
        print("      export TELEGRAM_BOT_TOKEN='your_token'")
        print("      export TELEGRAM_CHAT_ID='your_chat_id'")

    print("\n✅ Notification system tests complete!")
