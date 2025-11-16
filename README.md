# 🤖 ML Trading Assistant

**Production-Ready Automated Trading Analysis System**

An AI-powered trading assistant that analyzes markets, recommends high-probability trades, and learns from your results. Built with Claude AI, XGBoost ML, and modern data science tools.

---

## 🎯 What This System Does

- **Morning Briefing (6:00 AM)**: Market analysis + trade recommendations delivered to your phone
- **Trade Scanner (9:25 AM)**: Real-time opportunity detection before market open
- **Position Monitor (Every 30 min)**: Automated position tracking with exit recommendations
- **Evening Review (4:30 PM)**: Daily performance analysis and learning
- **ML-Powered**: Learns from your trades to improve recommendations over time

---

## ⚡ Quick Start

### 1. Install Dependencies

```bash
# Clone or download this repository
cd ml-trading-assistant

# Install Python packages
pip install -r requirements.txt
```

### 2. Set Up API Keys

Create a `.env` file in the project root:

```bash
# Required: Claude AI API
ANTHROPIC_API_KEY=your_anthropic_api_key_here

# Optional: Telegram notifications
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id

# Optional: Additional data sources
ALPHA_VANTAGE_KEY=your_alpha_vantage_key
```

**Get your Claude API key**: https://console.anthropic.com/

**Set up Telegram bot**:
1. Message @BotFather on Telegram → `/newbot`
2. Copy the bot token
3. Message @userinfobot to get your chat ID

### 3. Initialize System

```bash
# Run system tests
python main.py test

# Train initial ML model (uses synthetic data for bootstrap)
python main.py train

# Check system status
python main.py status
```

### 4. Run Your First Analysis

```bash
# Morning briefing
python main.py morning

# This will:
# - Fetch current market data for SPY, QQQ, VIX
# - Analyze market regime with Claude AI
# - Find high-probability trade setups
# - Send summary to your Telegram
```

---

## 📱 Daily Workflow

### Morning (Before Market Open)

```bash
python main.py morning
```

**You'll receive**:
- Market regime classification (Bullish, Bearish, Range-bound, etc.)
- 1-3 high-probability trade recommendations
- Exact strikes, premiums, and risk parameters
- ML prediction for each trade
- Review of current open positions

**Action**: Review recommendations, decide which trades to execute in Robinhood

### During Market Hours

```bash
python main.py monitor
```

**Runs every 30 minutes** (or manually):
- Tracks all open positions
- Alerts when profit targets hit (50% of max profit)
- Alerts when stop losses approached
- Recommends position adjustments

### After Market Close

```bash
python main.py review
```

**End-of-day summary**:
- Today's P&L
- Win/loss breakdown
- What worked, what didn't
- Key learnings for tomorrow
- Weekly performance metrics

---

## 💻 Dashboard

Launch the interactive web dashboard:

```bash
python main.py dashboard
```

**Or directly**:
```bash
streamlit run trading_system/dashboard.py
```

**Dashboard shows**:
- Real-time performance metrics
- Open positions with P&L
- Trade history and analytics
- Market data and charts
- Win rate by strategy
- Cumulative P&L curve

Access at: `http://localhost:8501`

---

## 🎓 How to Use Recommendations

### When You Get a Trade Recommendation

Example notification:
```
🎯 TRADE OPPORTUNITY

SPY cash_secured_put
Strike: $450
Expiration: 2024-12-13
Premium: $125
Max Risk: $500
Contracts: 2
Confidence: 78%
ML Win Prob: 82%

Reasoning: Sell SPY $450 puts with 5 DTE.
RSI: 58.3, Price vs 20MA: +0.7%. Low volatility
environment favors premium selling.
```

**Steps**:

1. **Review the setup**: Does it align with your risk tolerance?
2. **Check the market**: Open Robinhood, verify SPY price
3. **Execute the trade**:
   - Sell 2 contracts of SPY $450 PUT expiring 12/13
   - Target fill: $1.25 credit (or better)
4. **Log the trade**: After execution, add to the system

```bash
# Log trade execution (interactive prompt)
python -c "from trading_system.trade_logger import TradeLogger; logger = TradeLogger()"
```

Or use the dashboard to log trades manually.

### Position Management Rules

**Close positions when**:
1. ✅ **50% profit reached** (e.g., sold for $1.25 credit, buy back at $0.62)
2. ❌ **100% loss** (e.g., option now worth $2.50, cut the loss)
3. ⏰ **2 days before expiration** (close if profitable, let expire if losing but safe)
4. ⚠️ **System alerts you** (approaching strike, need to roll, etc.)

**Never**:
- Let losses run beyond 2x initial credit
- Hold through earnings (unless intentional)
- Ignore system alerts

---

## 🧠 The ML Model

### How It Works

The system trains an XGBoost model on your trade history:

**Inputs (Features)**:
- Market conditions: VIX level, RSI, volatility, trend
- Trade parameters: Strike distance, DTE, premium collected
- Time factors: Day of week, time of month
- Strategy type: CSP, iron condor, call spread

**Output**: Probability of winning the trade (0-100%)

### Training the Model

**Initial bootstrap** (no trade history yet):
```bash
python main.py train
```

Uses synthetic data (200+ simulated trades) to create baseline model.

**After real trades** (recommended weekly):
```bash
python main.py train
```

Model retrains on your actual results, learning YOUR edges.

### Model Accuracy

- **Target**: 65%+ accuracy (better than random)
- **Good**: 70%+ (actionable edge)
- **Excellent**: 75%+ (strong edge)

Check accuracy in dashboard: Settings → ML Model Status

---

## 📊 Strategy Playbook

### Cash-Secured Puts (Primary Strategy)

**When to use**:
- Bullish or neutral market regime
- VIX < 20 (low to normal volatility)
- RSI between 30-65 (not overbought)

**Parameters**:
- Strike: 3-5% below current price
- DTE: 3-7 days (prefer Friday expiration)
- Delta: 0.20-0.30
- Premium: $100-$150 per contract

**Example**:
```
SPY at $455
Sell $445 PUT (2.2% OTM)
Expiring in 5 days
Collect $125 credit
Max risk: $44,500 (if SPY → $0, unrealistic)
Realistic risk: ~$250 (2x credit)
Win if SPY stays above $445 (97.8% probability based on delta)
```

**Exit**:
- Close at 50% profit ($62.50 buyback)
- Stop at 100% loss ($250 buyback)

### Iron Condors

**When to use**:
- Range-bound market (low volatility)
- VIX < 15
- No major catalysts expected

**Parameters**:
- Sell puts 5% below, calls 5% above current price
- Wing width: 5 points
- Premium: $50-$75 per spread

**Example**:
```
SPY at $455
Sell $433/$428 put spread (5-wide)
Sell $477/$482 call spread (5-wide)
Collect $60 credit
Max risk: $440 ($500 width - $60 credit)
Win if SPY stays between $433-$477
```

### Call Spreads (Bearish Overlay)

**When to use**:
- Bearish regime
- RSI > 65 (overbought)
- Expecting pullback

**Parameters**:
- Sell call 2-3% above price
- Buy call 5 points higher
- Premium: $75+ per spread

**Less frequently used** - mainly as hedge when primary puts are threatened.

---

## 🚀 Deployment (24/7 Automation)

### Option 1: Railway.app (Recommended)

**Pros**: Runs 24/7, automatic scheduling, costs ~$5/month

1. **Create Railway account**: https://railway.app
2. **Connect GitHub**: Push this repo to GitHub, connect to Railway
3. **Set environment variables** in Railway dashboard:
   ```
   ANTHROPIC_API_KEY=...
   TELEGRAM_BOT_TOKEN=...
   TELEGRAM_CHAT_ID=...
   ```

4. **Add scheduler** (in `deployment/railway_scheduler.py`):
   ```python
   # Runs automatically:
   # 6:00 AM EST → Morning briefing
   # 9:25 AM EST → Trade scanner
   # 4:30 PM EST → Evening review
   ```

5. **Deploy**: Railway automatically deploys and runs

See `docs/RAILWAY_SETUP.md` for detailed instructions.

### Option 2: Local Scheduler (Free)

**Pros**: Free, full control
**Cons**: Requires your computer to be on

**On Mac/Linux** (cron):
```bash
# Edit crontab
crontab -e

# Add these lines:
0 6 * * 1-5 cd /path/to/ml-trading-assistant && python main.py morning
25 9 * * 1-5 cd /path/to/ml-trading-assistant && python main.py scan
30 16 * * 1-5 cd /path/to/ml-trading-assistant && python main.py review
```

**On Windows** (Task Scheduler):
See `docs/WINDOWS_SCHEDULER.md`

### Option 3: Heroku

Alternative to Railway. See `docs/HEROKU_SETUP.md`

---

## 💰 Cost Breakdown

### Claude API

- **Morning briefing**: ~500 tokens = $0.01
- **Position monitoring**: ~300 tokens = $0.006
- **Evening review**: ~400 tokens = $0.008
- **Daily total**: ~3,000 tokens = $0.06
- **Monthly**: ~$2-3

(Prices for Claude Sonnet 4.5 as of Jan 2025)

### Data Sources

- **yfinance**: Free (Yahoo Finance)
- **Alpha Vantage**: Free tier (500 calls/day) - optional

### Deployment

- **Railway/Heroku**: $5/month
- **Local**: $0 (just electricity)

### Telegram

- **Free** (unlimited messages)

### Total Monthly Cost

- **Minimal setup**: $2-3 (just API, run locally)
- **Full automation**: $7-8 (API + Railway)

---

## 🔒 Security & Risk Management

### API Key Safety

**Never commit API keys to git!**

- Use `.env` file (already in `.gitignore`)
- Use environment variables in production
- Rotate keys if exposed

### Trading Risk Management

**Built-in safeguards**:

1. **Max risk per trade**: $500 (configurable in `trading_system/config.py`)
2. **Max weekly loss**: $1,500 (system stops trading if hit)
3. **Max positions**: 5 concurrent (prevents over-exposure)
4. **Max per ticker**: 3 positions (diversification)

### Recommended Safety Practices

1. **Start small**: Use 1 contract until comfortable
2. **Paper trade first**: Log trades without executing for 2 weeks
3. **Never override stop losses**: If system says close, close
4. **Review weekly**: Check what's working, what's not
5. **Don't blindly follow**: You make final decision on every trade

---

## 📈 Performance Tracking

### Key Metrics

Track these in the dashboard:

1. **Win Rate**: Target 65-75%
2. **Profit Factor**: (Avg Win / Avg Loss) - Target >1.5
3. **Sharpe Ratio**: Risk-adjusted returns - Target >1.0
4. **Max Drawdown**: Largest peak-to-trough decline - Keep <$2,000

### When to Stop Trading

**Red flags**:
- Win rate drops below 50% for 2+ weeks
- Max drawdown exceeds $2,000
- 3+ losing weeks in a row
- You're not following the system rules

**Action**: Stop trading, review what changed, retrain ML model, restart with smaller size.

---

## 🛠️ Customization

### Adjusting Trading Parameters

Edit `trading_system/config.py`:

```python
# Example: More conservative settings
total_capital = 10000  # Reduce capital
max_risk_per_trade = 300  # Lower risk per trade
max_positions = 3  # Fewer positions
```

### Changing Notification Times

Edit `trading_system/config.py`:

```python
morning_brief_time = "05:30"  # Earlier briefing
trade_scan_time = "09:20"     # Earlier scan
```

### Adding New Tickers

```python
preferred_tickers = ["SPY", "QQQ", "IWM"]  # Add IWM
```

### Custom Strategies

See `docs/ADDING_STRATEGIES.md` for how to add your own strategies.

---

## 🐛 Troubleshooting

### "API key not configured"

**Solution**: Set `ANTHROPIC_API_KEY` environment variable
```bash
export ANTHROPIC_API_KEY=your_key_here
# Or add to .env file
```

### "No data returned"

**Solution**: Check internet connection, try different ticker
```bash
# Test data fetching
python -c "import yfinance as yf; print(yf.Ticker('SPY').history(period='1d'))"
```

### "Model not trained"

**Solution**: Run training
```bash
python main.py train
```

### Telegram not working

**Solution**: Verify token and chat ID
```bash
# Test Telegram
python -c "from trading_system.notifications import NotificationManager; NotificationManager().send_test_notification()"
```

### Dashboard won't load

**Solution**: Install streamlit, check port
```bash
pip install streamlit
streamlit run trading_system/dashboard.py --server.port 8502
```

See `docs/TROUBLESHOOTING.md` for more issues.

---

## 📚 Documentation

- `docs/USER_GUIDE.md` - Complete user manual
- `docs/API_GUIDE.md` - Working with Claude API after Code expires
- `docs/STRATEGY_PLAYBOOK.md` - Detailed strategy guide
- `docs/ML_MODEL_GUIDE.md` - Understanding the ML model
- `docs/DEPLOYMENT.md` - Production deployment
- `docs/BACKUP_PLAN.md` - What to do if system fails

---

## 🤝 Support

### Getting Help

1. Check `docs/TROUBLESHOOTING.md`
2. Review error messages in terminal
3. Check dashboard for system status
4. Test individual components with `python main.py test`

### Reporting Issues

This is a personal trading system. For questions:
- Review the documentation
- Check configuration settings
- Test API connections
- Verify market data access

---

## 📋 System Requirements

- **Python**: 3.9+ (3.10+ recommended)
- **OS**: Windows, macOS, or Linux
- **RAM**: 2GB minimum
- **Disk**: 500MB for code + data
- **Internet**: Required for market data and API calls

---

## ⚠️ Disclaimer

**This software is for educational and informational purposes only.**

- Not financial advice
- Past performance does not guarantee future results
- Options trading carries risk of loss
- You can lose more than your initial investment
- Always understand the trades you're making
- Use at your own risk

The author is not responsible for any trading losses.

---

## 🎯 Next Steps

1. ✅ Install and test the system
2. ✅ Run morning briefing for 1 week (paper trading)
3. ✅ Execute first trade with 1 contract
4. ✅ Log all trades and let ML model learn
5. ✅ Scale up gradually as confidence grows

**Remember**: This system is a tool to help you make better decisions, not a replacement for your judgment.

**Happy Trading!** 📈

---

## 📞 Quick Reference

```bash
# Daily commands
python main.py morning    # Morning analysis
python main.py scan       # Find trades
python main.py monitor    # Check positions
python main.py review     # Evening review

# Maintenance
python main.py train      # Train ML model
python main.py test       # Run tests
python main.py status     # System status

# Dashboard
python main.py dashboard  # Launch web UI
```

---

**Version**: 1.0.0
**Author**: Tanmay
**Built with**: Claude AI, XGBoost, Python, Streamlit
**License**: MIT
