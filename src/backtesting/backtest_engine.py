"""
Backtesting Engine
Tests trading strategy on historical data
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple
import logging

from src.core.trading_system import TradingSystem
from src.filters.market_regime import RegimeState
from src.filters.entry_triggers import TriggerType

logger = logging.getLogger(__name__)


class BacktestEngine:
    """
    Backtesting engine for swing trading strategy
    """

    def __init__(self, trading_system: TradingSystem, config: Dict):
        """
        Initialize backtest engine

        Args:
            trading_system: TradingSystem instance
            config: Configuration dictionary
        """
        self.system = trading_system
        self.config = config
        self.backtest_config = config.get('backtesting', {})

        # Backtest state
        self.initial_capital = self.backtest_config.get('initial_capital', 100000)
        self.commission = self.backtest_config.get('commission_per_share', 0.005)
        self.slippage = self.backtest_config.get('slippage_pct', 0.1)

        # Results
        self.trades = []
        self.equity_curve = []
        self.open_positions = []

    def run_backtest(self, universe: List[str], start_date: str, end_date: str) -> Dict:
        """
        Run backtest on universe of stocks

        Args:
            universe: List of stock symbols to trade
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)

        Returns:
            Dictionary with backtest results
        """
        logger.info(f"Starting backtest from {start_date} to {end_date}")
        logger.info(f"Universe: {len(universe)} stocks")

        # Reset state
        account_value = self.initial_capital
        peak_value = self.initial_capital
        self.trades = []
        self.equity_curve = []
        self.open_positions = []

        # Generate trading days
        trading_days = pd.date_range(start=start_date, end=end_date, freq='B')  # Business days

        for current_date in trading_days:
            date_str = current_date.strftime('%Y-%m-%d')
            logger.debug(f"Processing {date_str}")

            # Update system account value
            self.system.update_account_value(account_value)

            # Check market regime
            regime, _ = self.system.market_regime.get_regime(date_str)

            if not self.system.market_regime.is_trading_allowed(regime):
                logger.debug(f"{date_str}: Trading not allowed in {regime.value} regime")
                continue

            # Check open positions for exits
            self._check_exits(current_date)

            # Look for new entries (if we have room)
            max_positions = self.config.get('account', {}).get('max_concurrent_positions', 10)

            if len(self.open_positions) < max_positions:
                setups = self._scan_for_setups(universe, date_str)

                for setup in setups:
                    if len(self.open_positions) >= max_positions:
                        break

                    # Enter position
                    self._enter_position(setup, current_date)

            # Calculate account value
            account_value = self._calculate_account_value(current_date)

            # Update peak
            if account_value > peak_value:
                peak_value = account_value

            # Record equity
            self.equity_curve.append({
                'date': date_str,
                'account_value': account_value,
                'peak_value': peak_value,
                'drawdown_pct': ((peak_value - account_value) / peak_value) * 100,
                'open_positions': len(self.open_positions)
            })

        # Close any remaining positions
        self._close_all_positions(trading_days[-1])

        # Generate results
        results = self._generate_results()

        logger.info(f"Backtest complete. Final account value: ${account_value:,.2f}")

        return results

    def _scan_for_setups(self, universe: List[str], date: str) -> List[Dict]:
        """Scan for setups on a specific date"""
        setups = []

        for ticker in universe:
            try:
                # Quick filters
                analysis = self.system.analyze_stock(ticker, date)

                if analysis.get('can_trade', False):
                    setups.append({
                        'ticker': ticker,
                        'date': date,
                        'analysis': analysis
                    })

            except Exception as e:
                logger.debug(f"Error scanning {ticker} on {date}: {e}")
                continue

        return setups

    def _enter_position(self, setup: Dict, entry_date: pd.Timestamp):
        """Enter a position based on setup"""
        ticker = setup['ticker']
        analysis = setup['analysis']

        # Get pricing data
        df = self.system.data_fetcher.get_stock_data(ticker, period="1y")
        if df.empty:
            return

        # Find entry price (with slippage)
        try:
            entry_row = df.loc[entry_date.strftime('%Y-%m-%d')]
        except KeyError:
            return

        entry_price = entry_row['Close'] * (1 + self.slippage / 100)

        # Get position details
        position_details = analysis.get('position_sizing', {})
        shares = position_details.get('shares', 0)

        if shares == 0:
            return

        # Calculate commission
        commission_cost = shares * self.commission

        position = {
            'ticker': ticker,
            'entry_date': entry_date.strftime('%Y-%m-%d'),
            'entry_price': entry_price,
            'shares': shares,
            'stop_loss': analysis.get('stop_loss', {}).get('stop_price', 0),
            'target1': analysis.get('profit_targets', {}).get('target1_price', 0),
            'cost_basis': (entry_price * shares) + commission_cost,
            'is_aplus': analysis.get('is_aplus', False),
            'target1_hit': False,
            'remaining_shares': shares
        }

        self.open_positions.append(position)

        logger.info(
            f"ENTRY: {ticker} on {entry_date.strftime('%Y-%m-%d')} @ ${entry_price:.2f}, "
            f"{shares} shares"
        )

    def _check_exits(self, current_date: pd.Timestamp):
        """Check open positions for exit conditions"""
        positions_to_close = []

        for position in self.open_positions:
            ticker = position['ticker']

            # Get price data
            df = self.system.data_fetcher.get_stock_data(ticker, period="6mo")
            if df.empty:
                continue

            try:
                current_row = df.loc[current_date.strftime('%Y-%m-%d')]
            except KeyError:
                continue

            current_price = current_row['Close']
            low_price = current_row['Low']

            # Check stop loss
            if low_price <= position['stop_loss']:
                exit_price = position['stop_loss'] * (1 - self.slippage / 100)
                self._exit_position(position, current_date, exit_price, 'stop_loss')
                positions_to_close.append(position)
                continue

            # Check Target 1 (if not already hit)
            if not position['target1_hit'] and current_price >= position['target1']:
                # Sell 50%
                target1_exit_price = position['target1'] * (1 - self.slippage / 100)
                shares_to_sell = position['shares'] // 2
                self._partial_exit(position, current_date, shares_to_sell,
                                 target1_exit_price, 'target1')
                position['target1_hit'] = True

            # Check Target 2 (20-day EMA trail) if Target 1 already hit
            if position['target1_hit']:
                df_recent = df.loc[:current_date.strftime('%Y-%m-%d')]
                ema_20 = df_recent['Close'].ewm(span=20, adjust=False).mean().iloc[-1]

                # Exit if close below 20 EMA
                if current_price < ema_20:
                    exit_price = current_price * (1 - self.slippage / 100)
                    self._exit_position(position, current_date, exit_price, 'target2_ema')
                    positions_to_close.append(position)
                    continue

            # Check time stop (10 days, < 1R profit)
            entry_date = pd.to_datetime(position['entry_date'])
            days_held = (current_date - entry_date).days

            if days_held >= 10:
                # Calculate current R
                risk_per_share = position['entry_price'] - position['stop_loss']
                current_r = (current_price - position['entry_price']) / risk_per_share if risk_per_share > 0 else 0

                if current_r < 1.0:
                    exit_price = current_price * (1 - self.slippage / 100)
                    self._exit_position(position, current_date, exit_price, 'time_stop')
                    positions_to_close.append(position)
                    continue

        # Remove closed positions
        for pos in positions_to_close:
            if pos in self.open_positions:
                self.open_positions.remove(pos)

    def _exit_position(self, position: Dict, exit_date: pd.Timestamp,
                      exit_price: float, exit_reason: str):
        """Exit a position completely"""
        shares = position['remaining_shares']
        commission_cost = shares * self.commission

        proceeds = (exit_price * shares) - commission_cost
        cost = (position['entry_price'] * shares) + commission_cost
        profit_loss = proceeds - cost

        # Calculate R-multiple
        risk_per_share = position['entry_price'] - position['stop_loss']
        total_risk = risk_per_share * position['shares']
        r_multiple = profit_loss / total_risk if total_risk > 0 else 0

        trade = {
            'ticker': position['ticker'],
            'entry_date': position['entry_date'],
            'exit_date': exit_date.strftime('%Y-%m-%d'),
            'entry_price': position['entry_price'],
            'exit_price': exit_price,
            'shares': position['shares'],
            'holding_days': (exit_date - pd.to_datetime(position['entry_date'])).days,
            'profit_loss': profit_loss,
            'r_multiple': r_multiple,
            'exit_reason': exit_reason,
            'is_aplus': position['is_aplus']
        }

        self.trades.append(trade)

        logger.info(
            f"EXIT: {position['ticker']} on {exit_date.strftime('%Y-%m-%d')} @ ${exit_price:.2f}, "
            f"P/L: ${profit_loss:.2f} ({r_multiple:.2f}R), Reason: {exit_reason}"
        )

    def _partial_exit(self, position: Dict, exit_date: pd.Timestamp,
                     shares_sold: int, exit_price: float, exit_type: str):
        """Partial exit (Target 1)"""
        commission_cost = shares_sold * self.commission
        proceeds = (exit_price * shares_sold) - commission_cost

        position['remaining_shares'] -= shares_sold

        logger.info(
            f"PARTIAL EXIT: {position['ticker']} on {exit_date.strftime('%Y-%m-%d')}, "
            f"{shares_sold} shares @ ${exit_price:.2f} ({exit_type})"
        )

    def _close_all_positions(self, exit_date: pd.Timestamp):
        """Close all remaining positions at end of backtest"""
        for position in self.open_positions:
            df = self.system.data_fetcher.get_stock_data(position['ticker'], period="1y")
            if not df.empty:
                try:
                    exit_price = df.loc[exit_date.strftime('%Y-%m-%d')]['Close']
                    self._exit_position(position, exit_date, exit_price, 'backtest_end')
                except KeyError:
                    exit_price = df.iloc[-1]['Close']
                    self._exit_position(position, exit_date, exit_price, 'backtest_end')

        self.open_positions = []

    def _calculate_account_value(self, current_date: pd.Timestamp) -> float:
        """Calculate current account value including open positions"""
        # Start with cash
        cash = self.initial_capital

        # Subtract cost of open positions
        for pos in self.open_positions:
            cash -= pos['cost_basis']

        # Add value of open positions at current prices
        for pos in self.open_positions:
            df = self.system.data_fetcher.get_stock_data(pos['ticker'], period="6mo")
            if not df.empty:
                try:
                    current_price = df.loc[current_date.strftime('%Y-%m-%d')]['Close']
                    cash += current_price * pos['remaining_shares']
                except KeyError:
                    cash += pos['entry_price'] * pos['remaining_shares']

        # Add closed trade P/L
        for trade in self.trades:
            cash += trade['profit_loss']

        return cash

    def _generate_results(self) -> Dict:
        """Generate backtest performance metrics"""
        if not self.trades:
            return {'error': 'No trades executed'}

        trades_df = pd.DataFrame(self.trades)
        equity_df = pd.DataFrame(self.equity_curve)

        # Win/Loss metrics
        winning_trades = trades_df[trades_df['r_multiple'] > 0]
        losing_trades = trades_df[trades_df['r_multiple'] <= 0]

        total_trades = len(trades_df)
        wins = len(winning_trades)
        losses = len(losing_trades)
        win_rate = (wins / total_trades * 100) if total_trades > 0 else 0

        avg_win = winning_trades['r_multiple'].mean() if len(winning_trades) > 0 else 0
        avg_loss = losing_trades['r_multiple'].mean() if len(losing_trades) > 0 else 0

        # Profit metrics
        total_profit = winning_trades['profit_loss'].sum()
        total_loss = abs(losing_trades['profit_loss'].sum())
        net_profit = total_profit - total_loss
        profit_factor = total_profit / total_loss if total_loss > 0 else 0

        # R-metrics
        total_r = trades_df['r_multiple'].sum()
        avg_r = trades_df['r_multiple'].mean()

        # Drawdown
        max_drawdown = equity_df['drawdown_pct'].max()

        # Holding period
        avg_holding_days = trades_df['holding_days'].mean()

        # Final values
        final_value = equity_df['account_value'].iloc[-1] if not equity_df.empty else self.initial_capital
        total_return_pct = ((final_value - self.initial_capital) / self.initial_capital) * 100

        results = {
            'total_trades': total_trades,
            'wins': wins,
            'losses': losses,
            'win_rate': win_rate,
            'avg_win_r': avg_win,
            'avg_loss_r': avg_loss,
            'total_profit': total_profit,
            'total_loss': total_loss,
            'net_profit': net_profit,
            'profit_factor': profit_factor,
            'total_r': total_r,
            'avg_r': avg_r,
            'max_drawdown_pct': max_drawdown,
            'avg_holding_days': avg_holding_days,
            'initial_capital': self.initial_capital,
            'final_value': final_value,
            'total_return_pct': total_return_pct,
            'trades': trades_df,
            'equity_curve': equity_df
        }

        return results

    def print_results(self, results: Dict):
        """Print formatted backtest results"""
        if 'error' in results:
            print(f"\nError: {results['error']}\n")
            return

        summary = [
            f"\n{'='*70}",
            f"BACKTEST RESULTS",
            f"{'='*70}",
            f"\nCAPITAL:",
            f"  Initial: ${results['initial_capital']:,.2f}",
            f"  Final: ${results['final_value']:,.2f}",
            f"  Net Profit: ${results['net_profit']:,.2f}",
            f"  Total Return: {results['total_return_pct']:.2f}%",
            f"\nTRADE STATISTICS:",
            f"  Total Trades: {results['total_trades']}",
            f"  Wins: {results['wins']} ({results['win_rate']:.1f}%)",
            f"  Losses: {results['losses']}",
            f"  Average Holding: {results['avg_holding_days']:.1f} days",
            f"\nPERFORMANCE METRICS:",
            f"  Average Win: {results['avg_win_r']:.2f}R",
            f"  Average Loss: {results['avg_loss_r']:.2f}R",
            f"  Total R: {results['total_r']:.2f}R",
            f"  Average R: {results['avg_r']:.2f}R",
            f"  Profit Factor: {results['profit_factor']:.2f}",
            f"  Max Drawdown: {results['max_drawdown_pct']:.2f}%",
            f"{'='*70}\n"
        ]

        print("\n".join(summary))
