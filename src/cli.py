"""
Command Line Interface
Main CLI for the swing trading system
"""

import click
import yaml
from pathlib import Path
from datetime import datetime
import logging

from src.core.trading_system import TradingSystem
from src.execution.trade_tracker import TradeTracker
from src.utils.performance_report import PerformanceReporter
from src.backtesting.backtest_engine import BacktestEngine

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@click.group()
@click.version_option(version='1.0.0')
def cli():
    """
    Swing Trading System - Systematic swing trading for U.S. equities

    A multi-layered trading system with market regime filters, sector strength
    analysis, technical entry criteria, and risk management.
    """
    pass


@cli.command()
@click.option('--config', default='config/config.yaml', help='Path to config file')
@click.option('--account', type=float, help='Account value (overrides config)')
def market(config, account):
    """Show current market overview and sector strength"""
    system = TradingSystem(config_path=config, account_value=account)
    overview = system.get_market_overview()
    print(overview)


@cli.command()
@click.argument('ticker')
@click.option('--config', default='config/config.yaml', help='Path to config file')
@click.option('--account', type=float, help='Account value')
@click.option('--full', is_flag=True, help='Show full analysis details')
def analyze(ticker, config, account, full):
    """Analyze a stock for trading setup"""
    system = TradingSystem(config_path=config, account_value=account)

    click.echo(f"\nAnalyzing {ticker.upper()}...\n")

    analysis = system.analyze_stock(ticker.upper())

    if 'error' in analysis:
        click.echo(f"Error: {analysis['error']}", err=True)
        return

    # Show basic summary
    click.echo(f"Ticker: {analysis['ticker']}")
    click.echo(f"Sector: {analysis['sector']}")
    click.echo(f"Market Regime: {analysis['market_regime']['regime']}")
    click.echo(f"Sector Strong: {'✓' if analysis['is_sector_strong'] else '✗'}")
    click.echo(f"Meets Criteria: {'✓' if analysis['meets_criteria'] else '✗'}")
    click.echo(f"Entry Trigger: {analysis['trigger_type']}")
    click.echo(f"A+ Setup: {'✓' if analysis['is_aplus'] else '✗'}")
    click.echo(f"Can Trade: {'✓ YES' if analysis['can_trade'] else '✗ NO'}")

    # Show trade plan if valid
    if analysis['can_trade']:
        click.echo("\n" + "="*60)
        trade_plan = system.create_trade_plan(ticker.upper())
        plan_summary = system.get_trade_plan_summary(trade_plan)
        print(plan_summary)

    if full:
        click.echo("\nFull Analysis:")
        import json
        click.echo(json.dumps(analysis, indent=2, default=str))


@cli.command()
@click.option('--universe', required=True, help='Comma-separated list of tickers or path to file')
@click.option('--config', default='config/config.yaml', help='Path to config file')
@click.option('--account', type=float, help='Account value')
@click.option('--output', help='Save results to file')
def scan(universe, config, account, output):
    """Scan universe of stocks for trading setups"""
    system = TradingSystem(config_path=config, account_value=account)

    # Parse universe
    if Path(universe).exists():
        # Read from file
        with open(universe, 'r') as f:
            tickers = [line.strip() for line in f if line.strip()]
    else:
        # Parse comma-separated list
        tickers = [t.strip().upper() for t in universe.split(',')]

    click.echo(f"\nScanning {len(tickers)} stocks for setups...\n")

    setups = system.scan_for_setups(tickers)

    if not setups:
        click.echo("No valid setups found.")
        return

    click.echo(f"Found {len(setups)} valid setups:\n")
    click.echo(f"{'Ticker':<8} {'Sector':<20} {'Trigger':<15} {'A+':<5} {'Criteria':<10}")
    click.echo("-" * 70)

    for setup in setups:
        aplus_marker = "✓" if setup['is_aplus'] else ""
        click.echo(
            f"{setup['ticker']:<8} {setup['sector']:<20} "
            f"{setup['trigger_type']:<15} {aplus_marker:<5} "
            f"{setup['criteria_met']}/7"
        )

    if output:
        import json
        with open(output, 'w') as f:
            json.dump(setups, f, indent=2, default=str)
        click.echo(f"\nResults saved to {output}")


@cli.command()
@click.option('--universe', required=True, help='Comma-separated tickers or file path')
@click.option('--start', required=True, help='Start date (YYYY-MM-DD)')
@click.option('--end', required=True, help='End date (YYYY-MM-DD)')
@click.option('--config', default='config/config.yaml', help='Path to config file')
@click.option('--output', help='Save results to file')
def backtest(universe, start, end, config, output):
    """Run backtest on historical data"""

    # Parse universe
    if Path(universe).exists():
        with open(universe, 'r') as f:
            tickers = [line.strip() for line in f if line.strip()]
    else:
        tickers = [t.strip().upper() for t in universe.split(',')]

    click.echo(f"\nRunning backtest...")
    click.echo(f"Universe: {len(tickers)} stocks")
    click.echo(f"Period: {start} to {end}\n")

    # Initialize system and backtest engine
    system = TradingSystem(config_path=config)
    engine = BacktestEngine(system, system.config)

    # Run backtest
    results = engine.run_backtest(tickers, start, end)

    # Print results
    engine.print_results(results)

    # Save if requested
    if output:
        import json
        # Convert DataFrames to dict for JSON serialization
        results_json = {k: v.to_dict() if hasattr(v, 'to_dict') else v
                       for k, v in results.items()
                       if k not in ['trades', 'equity_curve']}

        with open(output, 'w') as f:
            json.dump(results_json, f, indent=2, default=str)

        # Save trades to CSV
        if 'trades' in results and not results['trades'].empty:
            trades_file = output.replace('.json', '_trades.csv')
            results['trades'].to_csv(trades_file, index=False)
            click.echo(f"Trades saved to {trades_file}")

        click.echo(f"Results saved to {output}")


@cli.command()
@click.option('--config', default='config/config.yaml', help='Path to config file')
def report(config):
    """Generate performance report from trade log"""

    # Load config to get database path
    with open(config, 'r') as f:
        cfg = yaml.safe_load(f)

    db_path = cfg.get('tracking', {}).get('performance_db', 'logs/performance.db')

    tracker = TradeTracker(db_path=db_path)
    reporter = PerformanceReporter(tracker)

    reporter.print_report()


@cli.command()
@click.option('--config', default='config/config.yaml', help='Path to config file')
def trades(config):
    """List recent trades"""

    # Load config
    with open(config, 'r') as f:
        cfg = yaml.safe_load(f)

    db_path = cfg.get('tracking', {}).get('performance_db', 'logs/performance.db')

    tracker = TradeTracker(db_path=db_path)

    # Show open trades
    open_trades = tracker.get_open_trades()
    if open_trades:
        click.echo(f"\nOpen Trades ({len(open_trades)}):")
        click.echo(f"{'ID':<5} {'Ticker':<8} {'Entry Date':<12} {'Entry $':<10} {'Stop $':<10} {'Shares':<8}")
        click.echo("-" * 70)
        for trade in open_trades:
            click.echo(
                f"{trade['trade_id']:<5} {trade['ticker']:<8} "
                f"{trade['entry_date']:<12} ${trade['entry_price']:<9.2f} "
                f"${trade['stop_loss_price']:<9.2f} {trade['shares']:<8}"
            )
    else:
        click.echo("\nNo open trades.")

    # Show recent closed trades
    closed_trades = tracker.get_closed_trades(limit=10)
    if closed_trades:
        click.echo(f"\nRecent Closed Trades ({len(closed_trades)}):")
        click.echo(f"{'ID':<5} {'Ticker':<8} {'Exit Date':<12} {'P/L $':<12} {'R':<8} {'Reason':<15}")
        click.echo("-" * 70)
        for trade in closed_trades:
            pl_str = f"${trade['profit_loss']:,.2f}" if trade['profit_loss'] else "N/A"
            r_str = f"{trade['r_multiple']:.2f}R" if trade['r_multiple'] else "N/A"
            click.echo(
                f"{trade['trade_id']:<5} {trade['ticker']:<8} "
                f"{trade['exit_date'] or 'N/A':<12} {pl_str:<12} "
                f"{r_str:<8} {trade['exit_reason'] or 'N/A':<15}"
            )
    else:
        click.echo("\nNo closed trades.")

    click.echo()


@cli.command()
@click.option('--config', default='config/config.yaml', help='Path to config file')
def init(config):
    """Initialize system (create logs directory, database, etc.)"""

    # Load config
    with open(config, 'r') as f:
        cfg = yaml.safe_load(f)

    # Create directories
    log_dir = Path(cfg.get('tracking', {}).get('log_directory', 'logs'))
    log_dir.mkdir(parents=True, exist_ok=True)

    data_dir = Path(cfg.get('data', {}).get('cache_dir', 'data/cache'))
    data_dir.mkdir(parents=True, exist_ok=True)

    # Initialize database
    db_path = cfg.get('tracking', {}).get('performance_db', 'logs/performance.db')
    tracker = TradeTracker(db_path=db_path)

    click.echo("✓ System initialized successfully")
    click.echo(f"  - Log directory: {log_dir}")
    click.echo(f"  - Data cache: {data_dir}")
    click.echo(f"  - Database: {db_path}")


if __name__ == '__main__':
    cli()
