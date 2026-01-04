# Swing Trading System - Usage Guide

## Quick Start

### 1. Installation

```bash
# Clone repository
git clone https://github.com/GovindarajanL/swing-trading.git
cd swing-trading

# Install dependencies
pip install -r requirements.txt

# Or install as package
pip install -e .

# Initialize system
python -m src.cli init
```

### 2. Configuration

Edit `config/config.yaml` to customize:
- Account settings
- Risk parameters
- Filter thresholds
- Data sources

### 3. Basic Commands

#### Check Market Overview
```bash
python -m src.cli market
```

Shows current market regime, sector strength rankings, and portfolio status.

#### Analyze a Stock
```bash
python -m src.cli analyze AAPL
```

Comprehensive analysis of a single stock including:
- Market regime check
- Sector strength
- Stock selection criteria
- Entry triggers
- Position sizing
- Trade plan (if valid setup)

#### Scan for Setups
```bash
# Scan from comma-separated list
python -m src.cli scan --universe AAPL,MSFT,NVDA,GOOGL

# Scan from file
python -m src.cli scan --universe example_universe.txt

# Save results
python -m src.cli scan --universe example_universe.txt --output setups.json
```

#### Run Backtest
```bash
python -m src.cli backtest \
  --universe example_universe.txt \
  --start 2023-01-01 \
  --end 2024-12-31 \
  --output backtest_results.json
```

#### View Performance Report
```bash
python -m src.cli report
```

#### View Trades
```bash
python -m src.cli trades
```

## Python API Usage

### Basic Analysis

```python
from src.core.trading_system import TradingSystem

# Initialize system
system = TradingSystem(account_value=100000)

# Get market overview
overview = system.get_market_overview()
print(overview)

# Analyze a stock
analysis = system.analyze_stock('AAPL')
print(f"Can trade: {analysis['can_trade']}")

# Create trade plan
if analysis['can_trade']:
    trade_plan = system.create_trade_plan('AAPL')
    summary = system.get_trade_plan_summary(trade_plan)
    print(summary)
```

### Scanning for Setups

```python
# Define universe
universe = ['AAPL', 'MSFT', 'NVDA', 'GOOGL', 'AMD']

# Scan for setups
setups = system.scan_for_setups(universe)

# Display results
for setup in setups:
    print(f"{setup['ticker']}: {setup['trigger_type']} - A+: {setup['is_aplus']}")
```

### Trade Tracking

```python
from src.execution.trade_tracker import TradeTracker

# Initialize tracker
tracker = TradeTracker()

# Log a trade entry
trade_plan = system.create_trade_plan('AAPL')
trade_id = tracker.log_trade_entry(trade_plan)

# Log partial exit (Target 1)
tracker.log_partial_exit(
    trade_id=trade_id,
    shares_sold=50,
    exit_price=156.50,
    exit_type='target1'
)

# Close trade completely
tracker.close_trade(
    trade_id=trade_id,
    exit_price=165.00,
    exit_reason='target2_ema'
)

# View open trades
open_trades = tracker.get_open_trades()
for trade in open_trades:
    print(f"{trade['ticker']}: Entry ${trade['entry_price']:.2f}")
```

### Running Backtests

```python
from src.backtesting.backtest_engine import BacktestEngine

# Initialize backtest engine
engine = BacktestEngine(system, system.config)

# Define universe and period
universe = ['AAPL', 'MSFT', 'NVDA', 'GOOGL', 'AMD']
start_date = '2023-01-01'
end_date = '2024-12-31'

# Run backtest
results = engine.run_backtest(universe, start_date, end_date)

# Print results
engine.print_results(results)

# Access detailed metrics
print(f"Win Rate: {results['win_rate']:.1f}%")
print(f"Total R: {results['total_r']:.2f}R")
print(f"Profit Factor: {results['profit_factor']:.2f}")
```

### Performance Reporting

```python
from src.utils.performance_report import PerformanceReporter

# Initialize reporter
reporter = PerformanceReporter(tracker)

# Generate report
report = reporter.generate_report()

# Print formatted report
reporter.print_report(report)

# Export trades to CSV
reporter.export_trades_to_csv('my_trades.csv')
```

## Workflow Examples

### Daily Trading Routine

1. **Morning Check (Before Market Open)**
```bash
# Check market regime and sector strength
python -m src.cli market

# Scan watchlist for setups
python -m src.cli scan --universe watchlist.txt
```

2. **Analyze Specific Stocks**
```bash
# Deep dive on interesting setups
python -m src.cli analyze AAPL --full
python -m src.cli analyze MSFT --full
```

3. **Execute Trades**
- Use trade plan from analysis
- Place orders manually via broker
- Log trade entry in system

4. **End of Day**
```bash
# Check open positions
python -m src.cli trades

# Update account value if needed
```

### Weekly Review

```bash
# Generate performance report
python -m src.cli report

# Review closed trades
python -m src.cli trades
```

### Strategy Testing

```bash
# Run backtest on historical data
python -m src.cli backtest \
  --universe SP500.txt \
  --start 2022-01-01 \
  --end 2024-12-31 \
  --output backtest_2022_2024.json

# Analyze results
# Review equity curve
# Adjust parameters if needed
```

## Advanced Configuration

### Custom Risk Parameters

Edit `config/config.yaml`:

```yaml
risk:
  standard_risk_pct: 1.0  # Change to 0.5 for more conservative
  aplus_risk_pct: 2.0     # Change to 1.5 for less aggressive

  drawdown_thresholds:
    normal: 10
    reduced: 15
    halt: 20  # Increase for more tolerance
```

### Custom A+ Criteria

```yaml
aplus_criteria:
  min_criteria_met: 4  # Change to 5 for stricter A+ definition

  criteria:
    bounce_off_50ma_tolerance_pct: 2.0  # Tighten to 1.0
    sector_outperformance_min_pct: 3.0  # Increase to 5.0
```

### Custom Exit Strategy

```yaml
exit_strategy:
  target1_r_multiple: 2.0      # Change to 1.5 or 3.0
  target2_ema_period: 20       # Change to 10 or 30
  time_stop_days: 10           # Adjust as needed
  time_stop_min_profit_r: 1.0  # Change threshold
```

## Tips and Best Practices

### 1. Start with Paper Trading
- Run system with paper trades for at least 20 trades
- Use reduced risk (0.5%) during paper trading
- Document all decisions

### 2. Keep a Trade Journal
- Record why you took each trade
- Note deviations from system rules
- Review monthly

### 3. Trust the System
- Don't override filters based on "gut feel"
- Don't average down on losers
- Don't move stops lower

### 4. Regular Backtesting
- Backtest every quarter
- Test on different market conditions
- Validate edge still exists

### 5. Risk Management First
- Never risk more than 2% on any single trade
- Respect drawdown circuit breakers
- Don't trade if regime is bearish and you're uncomfortable

## Troubleshooting

### No Setups Found
- Check market regime (may be bearish)
- Verify sector strength
- Expand universe
- Review filter settings

### Data Errors
- Clear cache: `rm -rf data/cache/*`
- Check internet connection
- Verify ticker symbols

### Performance Issues
- Enable caching in config
- Reduce universe size for scans
- Use more specific date ranges

## Support

For issues or questions:
1. Check documentation
2. Review requirements document
3. Open an issue on GitHub

## License

MIT License - For personal use only
