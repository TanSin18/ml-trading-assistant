# ⚡ QUICKSTART GUIDE

**Get up and running with ML Trading Assistant in 5 minutes**

---

## 🚀 Installation (2 minutes)

### Option 1: Automated Setup (Recommended)

```bash
# Make setup script executable
chmod +x scripts/quick_start.sh

# Run setup
./scripts/quick_start.sh
```

### Option 2: Manual Setup

```bash
# Install dependencies
pip install -r requirements.txt

# Create .env file
cp .env.example .env

# Edit .env and add your API key
nano .env  # or use your favorite editor
```

---

## 🔑 Get Your Claude API Key (1 minute)

1. Go to: https://console.anthropic.com/
2. Sign up or log in
3. Go to "API Keys"
4. Create a new key
5. Copy it to `.env`:

```bash
ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxxx
```

**Cost**: ~$2-3/month for daily trading usage

---

## 🧪 Test the System (1 minute)

```bash
# Run system tests
python main.py test
```

You should see:
```
✅ Configuration valid
✅ Database accessible
✅ Data collector working
✅ Claude API configured
✅ ALL TESTS PASSED
```

---

## 📊 Your First Analysis (1 minute)

```bash
# Run morning briefing
python main.py morning
```

**What you'll get**:
- Market regime analysis (Bullish, Bearish, etc.)
- Trade recommendations with exact strikes
- Risk assessment
- ML predictions for each trade

---

## 📱 Optional: Set Up Telegram Notifications

**Why**: Get alerts on your phone for trade opportunities

### 5-Minute Setup:

1. **Create Telegram bot**:
   - Open Telegram app
   - Search for `@BotFather`
   - Send `/newbot`
   - Follow prompts to create bot
   - Copy the token (looks like: `123456789:ABCdefGHIjklMNOpqrsTUVwxyz`)

2. **Get your chat ID**:
   - Search for `@userinfobot`
   - Send `/start`
   - Copy your ID (looks like: `987654321`)

3. **Add to .env**:
   ```bash
   TELEGRAM_BOT_TOKEN=123456789:ABCdefGHIjklMNOpqrsTUVwxyz
   TELEGRAM_CHAT_ID=987654321
   ```

4. **Test**:
   ```bash
   python -c "from trading_system.notifications import NotificationManager; NotificationManager().send_test_notification()"
   ```

You should get a message on Telegram!

---

## 🎯 Your First Trade (Practice Mode)

### Day 1-7: Paper Trading

**Don't use real money yet!** Just follow along:

1. **Morning routine**:
   ```bash
   python main.py morning
   ```

2. **Review recommendations**: System will suggest trades like:
   ```
   SPY $450 PUT
   Expiration: 2024-12-13
   Premium: $125
   Confidence: 78%
   ```

3. **Paper trade**: Write it down, don't execute

4. **Track in system** (to train ML):
   ```python
   # In Python shell
   from trading_system.trade_logger import TradeLogger, Trade
   from datetime import date, timedelta

   logger = TradeLogger()
   trade = Trade(
       entry_date=date.today(),
       ticker="SPY",
       strategy="cash_secured_put",
       option_type="PUT",
       strike=450.0,
       strike2=None,
       expiration=date.today() + timedelta(days=5),
       contracts=1,
       premium=125.0,
       underlying_price_entry=455.0,
       vix_entry=13.5,
       regime_entry="BULLISH_TRENDING",
       rsi_entry=58.3,
       ml_prediction=0.75,
       ml_confidence=0.82
   )

   trade_id = logger.log_trade_entry(trade)
   ```

5. **Close position** (when system recommends or at 50% profit):
   ```python
   logger.log_trade_exit(
       trade_id=trade_id,
       exit_date=date.today(),
       exit_price=0.62  # Bought back at $62 vs sold at $125
   )
   ```

### Day 8+: Real Trading (If Comfortable)

**Start with 1 contract only!**

Same process, but execute in Robinhood:

1. Get recommendation from system
2. Open Robinhood
3. Find the option (e.g., SPY $450 PUT expiring 12/13)
4. Sell to open (1 contract)
5. Log in system
6. Let system monitor
7. Close when system recommends or at 50% profit

---

## 📈 Daily Workflow

### Morning (Before 9:30 AM)

```bash
# 1. Morning briefing (6:00 AM or whenever you wake up)
python main.py morning

# 2. Check your phone for Telegram alert (if set up)
# 3. Review recommendations
# 4. Decide which trades to take
```

### During Market Hours

```bash
# Monitor positions (run hourly or let scheduler do it)
python main.py monitor
```

### After Market Close

```bash
# Evening review
python main.py review
```

### Weekly

```bash
# Retrain ML model (Sundays)
python main.py train

# Launch dashboard for deep analysis
python main.py dashboard
```

---

## 🖥️ Dashboard

**Visual interface for all your data**:

```bash
python main.py dashboard
```

Open browser to: `http://localhost:8501`

**What you'll see**:
- Performance charts
- Open positions
- Trade history
- Win rate analytics
- ML model status

---

## 🤖 Automation (Optional)

### Run Automatically Every Day

**On Mac/Linux**:

```bash
# Edit crontab
crontab -e

# Add:
0 6 * * 1-5 cd /path/to/ml-trading-assistant && python main.py morning
25 9 * * 1-5 cd /path/to/ml-trading-assistant && python main.py scan
30 16 * * 1-5 cd /path/to/ml-trading-assistant && python main.py review
```

**Or use the scheduler**:

```bash
python scripts/daily_scheduler.py
```

**On Windows**: See README.md for Task Scheduler setup

---

## 🆘 Troubleshooting

### "API key not configured"

```bash
# Check .env file exists and has API key
cat .env | grep ANTHROPIC

# Should show:
# ANTHROPIC_API_KEY=sk-ant-xxxxx

# If not, edit .env and add it
```

### "No data returned"

```bash
# Test internet connection
ping -c 3 google.com

# Test data fetching
python -c "import yfinance as yf; print(yf.Ticker('SPY').history(period='1d'))"
```

### "Model not trained"

```bash
# Train the model
python main.py train
```

### Something else broken?

```bash
# Run full diagnostics
python main.py test

# Check specific component
python -c "from trading_system.config import config; print(config.get_summary())"
```

---

## 📚 Next Steps

1. ✅ **Read the README.md** (comprehensive guide)
2. ✅ **Study docs/TRADE_PLAYBOOK.md** (strategy details)
3. ✅ **Paper trade for 1-2 weeks** (build confidence)
4. ✅ **Start with 1 contract** (real money, low risk)
5. ✅ **Scale gradually** (2 contracts after month 1, etc.)

---

## 💡 Pro Tips

### For Beginners

- **Week 1**: Just run morning briefing, don't trade
- **Week 2**: Paper trade recommended setups
- **Week 3**: Execute 1 trade with 1 contract
- **Week 4+**: Scale up if winning

### For Experienced Traders

- Review strategy parameters in `trading_system/config.py`
- Adjust risk limits to match your style
- Add your own indicators to ML model
- Customize notification settings

---

## ⚡ Quick Command Reference

```bash
# Daily use
python main.py morning    # Morning analysis
python main.py scan       # Find trades
python main.py monitor    # Check positions
python main.py review     # Evening summary

# Maintenance
python main.py train      # Train ML model
python main.py test       # Run tests
python main.py status     # Check system
python main.py dashboard  # Launch web UI
```

---

## 🎯 Success Criteria

**After 1 month, you should have**:
- ✅ 10-15 trades completed
- ✅ 65%+ win rate
- ✅ Net positive P&L
- ✅ ML model trained on your actual trades
- ✅ Confidence in the system

**If not**:
- Review what went wrong
- Check if you followed rules (50% profit target, stop losses)
- Verify market regime alignment
- Consider smaller position sizes

---

## 🔥 Common First-Time Mistakes

1. ❌ Trading too large (start with 1 contract!)
2. ❌ Ignoring stop losses (close losers quickly)
3. ❌ Getting greedy (take 50% profit, don't wait for 100%)
4. ❌ Trading in wrong regime (follow system recommendations)
5. ❌ Not logging trades (ML needs data to learn)

---

## ✅ Your First Day Checklist

- [ ] System installed and tested
- [ ] Claude API key configured
- [ ] Telegram set up (optional but recommended)
- [ ] Run morning briefing successfully
- [ ] Dashboard launches without errors
- [ ] Read TRADE_PLAYBOOK.md
- [ ] Understand cash-secured puts strategy
- [ ] Know your risk limits ($500 max per trade)
- [ ] Ready to paper trade for 1 week

---

**You're ready to go! Start with `python main.py morning` tomorrow morning.**

**Questions? Check README.md for detailed documentation.**

**Happy trading! 📈**
