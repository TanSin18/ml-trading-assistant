# 📖 Trading Strategy Playbook

**Complete guide to the trading strategies used by the ML Trading Assistant**

---

## 🎯 Trading Philosophy

### Core Principles

1. **Sell premium in high-probability situations** - We're the casino, not the gambler
2. **Risk management first** - Never risk more than you can afford to lose
3. **Consistency over home runs** - Target $100-200/day, not $1000 occasionally
4. **Follow the system** - Don't override recommendations without good reason
5. **Learn and adapt** - ML model improves as you trade

### Win Rate Expectations

- **Target**: 65-75% win rate
- **Break-even**: 50% (don't trade if model shows <55%)
- **Excellent**: 75%+ (means you're in a good market regime)

---

## Strategy #1: Cash-Secured Puts (Primary)

### Overview

Sell puts on stocks you'd be willing to own at the strike price. Collect premium, keep it if stock stays above strike.

### When to Use

✅ **Good Conditions**:
- Market regime: BULLISH_TRENDING or LOW_VOL
- VIX < 20 (preferably < 15)
- RSI: 30-65 (not overbought)
- Underlying in uptrend (above 20-day MA)
- No major earnings or Fed announcements

❌ **Avoid When**:
- VIX > 25 (too much uncertainty)
- RSI > 70 (overbought, pullback likely)
- Underlying in strong downtrend
- Day before earnings
- High implied volatility rank (IV > 50th percentile)

### Parameters

| Parameter | Value | Reasoning |
|-----------|-------|-----------|
| Strike Selection | 3-5% OTM | High probability of expiring worthless |
| Delta Range | 0.20 - 0.30 | ~70-80% probability of profit |
| Days to Expiration | 3-7 days | Maximize theta decay |
| Preferred Expiration | Friday | Weekly options, quick turnover |
| Premium Target | $100-$150/contract | Meaningful profit, not excessive risk |
| Max Contracts | Based on capital | Never more than max position size |

### Examples

#### Example 1: Ideal Setup

```
Market Context:
- SPY: $455 (trending up, above 20 & 50 MA)
- VIX: 13.2 (low volatility)
- RSI: 58 (neutral, not overbought)
- Regime: BULLISH_TRENDING

Trade:
- Sell SPY $448 PUT (1.5% OTM)
- Expiration: Friday (5 days)
- Premium: $125 per contract
- Delta: 0.25 (75% prob of profit)
- Contracts: 2
- Capital Required: $89,600 (if assigned)
- Realistic Max Risk: $250 (2x premium)

Win Scenario: SPY closes above $448 on Friday
- Keep entire $250 premium (for 2 contracts)
- 5-day return: 0.28% of capital required
- Annualized: ~20%+

Lose Scenario: SPY drops below $448
- Close early if approaching strike
- Max loss if held: Strike price * 100 - premium
```

#### Example 2: Less Ideal (Skip This)

```
Market Context:
- SPY: $455
- VIX: 22 (elevated)
- RSI: 72 (overbought)
- Regime: BULLISH_TRENDING but overextended

Analysis: SKIP
- VIX too high = more downside risk
- RSI overbought = pullback likely
- Even though trend is bullish, conditions not ideal
- System would rate this confidence < 60%
```

### Entry Checklist

Before selling cash-secured puts:

- [ ] Market regime confirmed (Bullish or Neutral)
- [ ] VIX < 20
- [ ] RSI between 30-65
- [ ] Underlying above 20-day moving average
- [ ] Premium meets minimum ($100/contract)
- [ ] Position size within limits
- [ ] ML model shows >65% win probability
- [ ] No earnings or major news within DTE

### Exit Rules

**Take Profit** (Choose one):
- ✅ Hit 50% of max profit (recommended)
  - Sold for $1.25, buy back at $0.62
- ✅ 2 days before expiration (if winning)
- ✅ Let expire worthless (if > $0.05)

**Stop Loss**:
- ❌ Option price doubles (100% loss)
  - Sold for $1.25, buy back at $2.50
- ❌ Underlying approaches strike with >3 DTE
  - SPY at $449 when strike is $448
- ❌ Market regime changes to BEARISH

**Adjustments**:
- 🔄 Roll down and out if still bullish
  - Close current put, sell lower strike further dated
- 🔄 Convert to spread if threatened
  - Buy protective put at lower strike

### Position Sizing

```python
# Based on $15K account

# Conservative (Recommended for beginners)
Capital per trade: $3,000
Max risk: $300
Contracts: 1-2

# Moderate (After 1 month success)
Capital per trade: $5,000
Max risk: $500
Contracts: 2-3

# Aggressive (After 3 months success)
Capital per trade: $7,500
Max risk: $750
Contracts: 3-5

# Never exceed 5 total positions across all strategies
```

---

## Strategy #2: Iron Condors

### Overview

Sell both a put spread and call spread. Profit if underlying stays within a range.

### When to Use

✅ **Good Conditions**:
- Market regime: RANGE_BOUND or LOW_VOL
- VIX < 15 (very low volatility)
- Underlying consolidating (not trending)
- Multiple days of low movement
- Historical volatility < implied volatility

❌ **Avoid When**:
- VIX > 18
- Strong trend in either direction
- High uncertainty (earnings, Fed, etc.)
- Low liquidity (wide bid-ask spreads)

### Parameters

| Parameter | Value | Reasoning |
|-----------|-------|-----------|
| Put Strike | 5-7% OTM | Downside protection |
| Call Strike | 5-7% OTM | Upside protection |
| Wing Width | 5 points | Risk vs reward balance |
| DTE | 5-10 days | Balance theta and risk |
| Premium Target | $50-$100/spread | Meaningful credit |
| Delta (short strikes) | 0.15-0.20 | ~80-85% prob of profit |

### Example

```
Market Context:
- SPY: $455 (range-bound between $450-$460)
- VIX: 12.5 (very low)
- Past 5 days: < 1% daily moves
- Regime: RANGE_BOUND

Iron Condor:
Sell $433 PUT / Buy $428 PUT (5-wide)
Sell $477 CALL / Buy $482 CALL (5-wide)

Premium Collected: $65 per spread
Max Risk: $435 ($500 wing - $65 credit)
Max Profit: $65
Breakevens: $432.35 put side, $477.65 call side

Win Scenario: SPY stays between $433-$477 (52-point range, 11%)
- Keep entire $65 premium
- Return on risk: 15% in 7 days

Manage: Close at 50% profit or if one side tested
```

### Management

**Early Exit Signals**:
- ✅ 50% profit reached → Close entire position
- ⚠️ One side tested (SPY within 1% of strike) → Close that side, keep other
- ❌ One side breached → Close entire position

**Adjustments**:
- Roll threatened side further out
- Add hedge (buy back threatened short, keep long)
- Close entire condor if both sides threatened

---

## Strategy #3: Call Spreads (Bearish Overlay)

### Overview

Sell call, buy higher call. Profit if underlying stays flat or drops. Used less frequently.

### When to Use

✅ **Good Conditions**:
- Market regime: BEARISH_TRENDING
- RSI > 65 (overbought)
- Price extended above moving averages
- Expecting pullback or consolidation
- As hedge when holding multiple puts

❌ **Avoid When**:
- Strong uptrend
- Low RSI (< 40)
- Just after pullback (might bounce)

### Parameters

| Parameter | Value | Reasoning |
|-----------|-------|-----------|
| Short Call Strike | 2-3% OTM | Resistance level |
| Wing Width | 5 points | Risk management |
| DTE | 5-7 days | Quick profit if correct |
| Premium Target | $75+/spread | Compensate for lower prob |
| Delta (short strike) | 0.25-0.30 | 70-75% prob of profit |

### Example

```
Market Context:
- SPY: $455
- RSI: 71 (overbought)
- Price: 3% above 20-day MA
- Regime: BEARISH (short-term)

Call Spread:
Sell $465 CALL / Buy $470 CALL

Premium: $80
Max Risk: $420 ($500 wing - $80)
Max Profit: $80

Win Scenario: SPY stays below $465
- Keep $80 premium
- Works if SPY drops, stays flat, or even rises to $464

Lose Scenario: SPY rallies above $465
- Stop loss at $160 (2x credit)
```

---

## Trade Management Rules

### The 50% Rule

**Close ANY position when you've captured 50% of max profit**

Why:
- Probability of additional profit decreases
- Risk increases exponentially near expiration
- Frees capital for new opportunities
- Proven to maximize long-term returns

Example:
```
Sold put for $1.00 credit
Currently worth $0.50
Profit so far: $0.50 (50%)

ACTION: Close by buying back at $0.50
Don't try to squeeze out the last $0.50
```

### The 2x Stop Loss Rule

**Close ANY position when loss reaches 2x initial credit**

Why:
- Prevents catastrophic losses
- Most losers don't recover
- Better to take small loss, move on
- Preserves capital for better setups

Example:
```
Sold put for $1.00 credit
Currently worth $2.00
Loss: $1.00 (100%)

ACTION: Close by buying back at $2.00
Accept the loss, don't hope for recovery
```

### Position Monitoring Schedule

- **9:30 AM**: Market open, check all positions
- **10:00 AM**: First 30-min candle, any big moves?
- **12:00 PM**: Midday check
- **3:00 PM**: Power hour begins, watch closely
- **3:50 PM**: Final decision time before close

### Weekly Review Checklist

Every Sunday evening:

- [ ] Review last week's trades
- [ ] Calculate win rate, total P&L
- [ ] Identify patterns (what worked, what didn't)
- [ ] Retrain ML model with new data
- [ ] Check if any strategy adjustments needed
- [ ] Plan position limits for next week
- [ ] Review economic calendar for week ahead

---

## Regime-Based Strategy Selection

### Market Regime Definitions

**BULLISH_TRENDING**
- Price > 20 MA > 50 MA
- RSI > 50
- Higher highs, higher lows
- → Strategy: Cash-secured puts

**BEARISH_TRENDING**
- Price < 20 MA < 50 MA
- RSI < 50
- Lower highs, lower lows
- → Strategy: Call spreads or stay out

**RANGE_BOUND**
- Price oscillating around 20 MA
- RSI between 40-60
- No clear trend
- → Strategy: Iron condors

**HIGH_VOL**
- VIX > 25
- Large daily ranges
- Uncertainty high
- → Strategy: Stay out or reduce size

**LOW_VOL**
- VIX < 15
- Small daily ranges
- Complacency high
- → Strategy: Premium selling (puts, condors)

---

## Risk Management Framework

### Per-Trade Limits

- Max risk per trade: $500
- Max capital per trade: $5,000 (20% of $15K)
- Max contracts per trade: Based on capital / strike price

### Portfolio Limits

- Max total positions: 5
- Max positions per ticker: 3
- Max correlation: No more than 3 positions in same direction
- Max weekly loss: $1,500 (stop trading if hit)

### Position Sizing Formula

```
Contracts = min(
    Available Capital / (Strike Price * 100),
    Max Risk Per Trade / Estimated Max Loss,
    Max Contracts Limit
)

Round down to whole number
Start with 1 contract if uncertain
```

---

## Common Mistakes to Avoid

### ❌ Don't Do This

1. **Letting losses run**
   - "It will come back" → Usually doesn't
   - Follow stop loss rules strictly

2. **Doubling down on losers**
   - "Selling more puts to lower my basis" → Recipe for disaster
   - Cut losses, move on

3. **Ignoring position sizing**
   - "I'll do 10 contracts because I'm confident" → One bad trade wipes you out
   - Stick to the limits

4. **Trading around earnings**
   - "I'll sell puts before earnings for big premium" → Volatility crush can hurt both ways
   - Stay away from earnings

5. **Revenge trading**
   - Just took a loss → Emotional, want to make it back immediately
   - Take a break, stick to the plan

6. **Overriding the system**
   - "System says stay out but I see a great setup" → Your bias is showing
   - Trust the data more than your gut

### ✅ Do This Instead

1. **Follow the rules religiously**
   - Especially stop losses and profit targets
   - Even when you think you know better

2. **Start small, scale gradually**
   - Week 1-2: 1 contract maximum
   - Week 3-4: 2 contracts if winning
   - Month 2+: Up to 3 contracts if consistently profitable

3. **Keep a trading journal**
   - System logs everything, but also write notes
   - "What was I thinking when I took this trade?"
   - Review monthly for patterns

4. **Calculate position size BEFORE entering**
   - Don't wing it
   - Use the formula, every time

5. **Take breaks after losses**
   - 2 losses in a row? Stop for the day
   - 3 losses in a week? Review strategy before next trade

---

## Performance Benchmarks

### Monthly Targets (Conservative)

```
Trading Capital: $15,000
Target Return: 5-8% per month ($750-$1,200)

Trades per month: 15-20
Win rate: 70%
Avg win: $80
Avg loss: $40

Expected monthly P&L:
= (15 trades * 0.70 * $80) + (15 trades * 0.30 * -$40)
= $840 - $180
= $660/month (4.4% return)
```

### Good vs Great vs Excellent

**Good Performance**:
- 65% win rate
- $500-$750/month profit
- Max drawdown < $500
- Following rules consistently

**Great Performance**:
- 70%+ win rate
- $750-$1,000/month profit
- Max drawdown < $300
- Adapting to regimes well

**Excellent Performance**:
- 75%+ win rate
- $1,000+/month profit
- Max drawdown < $200
- Mastering the system

---

## Quick Reference Card

Print this and keep it visible:

```
═══════════════════════════════════════════
         ML TRADING ASSISTANT RULES
═══════════════════════════════════════════

POSITION ENTRY:
☐ Regime confirmed (system recommendation)
☐ VIX check (< 20 for puts, < 15 for condors)
☐ RSI appropriate (30-65 for puts)
☐ Position size calculated
☐ ML confidence > 65%
☐ Within capital limits

POSITION EXIT:
✓ Close at 50% profit (don't be greedy)
✓ Close at 100% loss (don't hope)
✓ Close 2 days before expiration (if winning)
✓ Follow system alerts (check monitor)

LIMITS (DON'T BREAK):
• Max $500 risk per trade
• Max 5 total positions
• Max $1,500 weekly loss
• Max 3 positions per ticker

WHEN TO STAY OUT:
• VIX > 25 (too volatile)
• Before/after earnings
• After 2 losses in a row (take a break)
• System says "STAY_OUT"
• You're emotional or uncertain

DAILY ROUTINE:
6:00 AM - Morning briefing
9:25 AM - Check trade scanner
During day - Monitor positions
4:30 PM - Evening review

WEEKLY MAINTENANCE:
☐ Review all trades
☐ Retrain ML model
☐ Check win rate (target 65-75%)
☐ Adjust if needed

═══════════════════════════════════════════
     WHEN IN DOUBT, DON'T TRADE
═══════════════════════════════════════════
```

---

**Remember**: The goal is consistent, modest returns with controlled risk. Not home runs.

**$100-200/day × 20 trading days = $2,000-4,000/month**

That's $24,000-48,000/year from a $15,000 account, while keeping your $200K day job.

**Stick to the system. Let the ML learn. Scale gradually.**
