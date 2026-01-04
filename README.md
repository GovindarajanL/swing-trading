# Swing Trading System

A systematic swing trading strategy implementation for U.S. equities with multi-layered filtering, risk management, and backtesting capabilities.

## Overview

This system captures intermediate-term price movements in individual stocks using:
- Market regime filters (SPY/QQQ)
- Sector strength analysis
- Technical entry criteria
- Volatility-based risk management (ATR)
- Staged exit protocols (2R target + EMA trail)

## Features

- **Multi-Layer Filtering System**
  - Layer 1: Market Regime (SPY/QQQ vs 50 MA)
  - Layer 2: Sector Strength (Sector ETF analysis)
  - Layer 3: Stock Selection (Trend, RSI, Volume)

- **Risk Management**
  - 1-2% account risk per position
  - ATR-based stop losses
  - Maximum portfolio exposure controls
  - Drawdown circuit breakers

- **Exit Strategy**
  - Target 1: 50% position at 2R
  - Target 2: Trail remaining 50% with 20-day EMA
  - Time stop: Exit if < 1R profit after 10 days

- **Backtesting Engine**
  - Walk-forward analysis
  - Performance metrics (Sharpe, profit factor, win rate)
  - Trade-by-trade analysis

## Installation

```bash
pip install -r requirements.txt
```

## Quick Start

```python
from src.core.trading_system import TradingSystem

# Initialize system
system = TradingSystem(account_value=100000)

# Run market scan
candidates = system.scan_for_setups()

# Analyze specific stock
analysis = system.analyze_stock('AAPL')

# Run backtest
results = system.backtest(start_date='2023-01-01', end_date='2024-12-31')
```

## Project Structure

```
swing-trading/
├── src/
│   ├── core/              # Core trading logic
│   ├── data/              # Data fetching and storage
│   ├── filters/           # Market, sector, stock filters
│   ├── risk/              # Position sizing and risk management
│   ├── execution/         # Trade execution and order management
│   ├── backtesting/       # Backtesting engine
│   └── utils/             # Utility functions
├── config/                # Configuration files
├── tests/                 # Unit tests
├── logs/                  # Trade logs and performance data
└── notebooks/             # Analysis notebooks
```

## Configuration

Edit `config/config.yaml` to customize:
- Account settings
- Risk parameters
- Filter thresholds
- Broker API credentials

## Usage

### Scan for Trading Setups
```bash
python -m src.cli scan --date 2026-01-04
```

### Analyze Stock
```bash
python -m src.cli analyze AAPL
```

### Run Backtest
```bash
python -m src.cli backtest --start 2023-01-01 --end 2024-12-31
```

### View Performance Report
```bash
python -m src.cli report
```

## Risk Disclaimers

- This system does not guarantee profits
- Past performance does not indicate future results
- All trading involves risk of loss
- User assumes all responsibility for trading decisions

## Requirements

- Python 3.9+
- Market data access (yfinance or broker API)
- Minimum $25,000 account (PDT rule compliance)

## License

MIT License - For personal use only

## Author

Govind - Version 1.0 (January 4, 2026)
