# Quick Start Guide

Get started with the Swing Trading System in 5 minutes!

## Installation

```bash
# 1. Clone the repository
git clone https://github.com/GovindarajanL/swing-trading.git
cd swing-trading

# 2. Install dependencies
pip install -r requirements.txt

# 3. Initialize the system
python -m src.cli init
```

## Your First Commands

### 1. Check the Market
```bash
python -m src.cli market
```

This shows you:
- ✅ Current market regime (Bullish/Mixed/Bearish)
- 📊 Sector strength rankings
- 💼 Your portfolio status

### 2. Analyze a Stock
```bash
python -m src.cli analyze AAPL
```

Instant analysis:
- Is the market regime favorable?
- Is the sector strong?
- Does it meet all entry criteria?
- What's the entry price, stop, and position size?

### 3. Scan for Trading Setups
```bash
python -m src.cli scan --universe example_universe.txt
```

Finds all valid setups from your watchlist automatically!

### 4. Run a Backtest
```bash
python -m src.cli backtest \
  --universe example_universe.txt \
  --start 2023-01-01 \
  --end 2024-12-31
```

See how the strategy performed historically.

## Example Workflow

### Morning Routine (5 minutes)

```bash
# 1. Check market conditions
python -m src.cli market

# 2. Scan watchlist
python -m src.cli scan --universe my_watchlist.txt

# 3. Deep dive on interesting stocks
python -m src.cli analyze NVDA
python -m src.cli analyze MSFT
```

### After Taking a Trade

```python
from src.execution.trade_tracker import TradeTracker

tracker = TradeTracker()

# Log your entry
trade_plan = {
    'ticker': 'AAPL',
    'entry_price': 150.00,
    'stop_loss_price': 147.00,
    'shares': 100,
    'sector': 'Technology',
    # ... other details
}

trade_id = tracker.log_trade_entry(trade_plan)
```

### Weekly Review

```bash
# See your performance
python -m src.cli report

# Check your trades
python -m src.cli trades
```

## Key Concepts

### The 3-Layer Filter System

**Layer 1: Market Regime**
- Both SPY and QQQ must be > 50 MA for full risk
- Mixed regime = reduced risk
- Bearish regime = defensive mode

**Layer 2: Sector Strength**
- Sector ETF must be > 50 MA
- Sector must be outperforming SPY

**Layer 3: Stock Selection**
- Stock price > 50 MA
- RSI between 35-55
- Pullback to support
- Entry trigger (breakout or MA reclaim)

### Risk Management

- **Standard Setup**: 1% risk per trade
- **A+ Setup**: 2% risk (meets 4+ of 7 criteria)
- **Stop Loss**: 1× ATR below swing low
- **Max Positions**: 10 concurrent positions
- **Max per Sector**: 3 positions

### Exit Strategy

1. **Target 1 (2R)**: Exit 50% of position
2. **Target 2**: Trail remaining 50% with 20-day EMA
3. **Time Stop**: Exit if < 1R profit after 10 days

## What Makes a Setup "A+"?

Must meet **4 of 7** criteria:
1. ✅ Bouncing off 50 MA (within 2%)
2. ✅ Golden Cross (50 MA > 200 MA)
3. ✅ Sector outperforms SPY by >3%
4. ✅ RSI 40-50 (optimal zone)
5. ✅ Volume >2× average
6. ✅ Within 10% of 52-week high
7. ✅ Recent earnings beat

A+ setups get 2% risk vs 1% standard.

## Python API Quick Reference

```python
from src.core.trading_system import TradingSystem

# Initialize
system = TradingSystem(account_value=100000)

# Analyze a stock
analysis = system.analyze_stock('AAPL')

# Create trade plan
if analysis['can_trade']:
    plan = system.create_trade_plan('AAPL')
    print(system.get_trade_plan_summary(plan))

# Scan for setups
universe = ['AAPL', 'MSFT', 'NVDA']
setups = system.scan_for_setups(universe)
```

## Configuration

Edit `config/config.yaml` to customize:

```yaml
# Your settings
account:
  initial_value: 100000

risk:
  standard_risk_pct: 1.0
  aplus_risk_pct: 2.0

# ... many more options
```

## Next Steps

1. 📖 Read the full [USAGE.md](USAGE.md) guide
2. 📋 Review the [Requirements Document](docs/requirements.md) for strategy details
3. 🧪 Run backtests on historical data
4. 📝 Start paper trading
5. 🚀 Go live when comfortable

## Important Reminders

⚠️ **Risk Disclaimers**
- This system does NOT guarantee profits
- Past performance ≠ future results
- Trading involves substantial risk of loss
- Start with paper trading
- Never risk more than you can afford to lose

📚 **Best Practices**
- Follow the system rules strictly
- Don't override filters based on intuition
- Keep a trade journal
- Review performance monthly
- Backtest before changing parameters

## Getting Help

- 📖 Check [USAGE.md](USAGE.md) for detailed guides
- 🐛 Report issues on GitHub
- 💬 Review the requirements document

## Example Output

When you run `python -m src.cli market`:

```
============================================================
MARKET REGIME: BULLISH
============================================================
SPY: $450.25 ✓ ABOVE 50 MA ($445.30)
QQQ: $385.50 ✓ ABOVE 50 MA ($380.20)

Risk Multiplier: 1.00x
Trading Allowed: YES
============================================================

============================================================
SECTOR STRENGTH RANKINGS
============================================================
Sector                     ETF    50MA   Outperf    Status
Technology                 XLK    ✓      +5.20%     STRONG
Communication Services     XLC    ✓      +3.80%     STRONG
Consumer Discretionary     XLY    ✓      +2.10%     STRONG
...
```

Happy Trading! 🎯📈
