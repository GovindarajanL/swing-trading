"""
Performance Reporting
Generates performance reports and analytics
"""

import pandas as pd
import numpy as np
from typing import Dict, List
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class PerformanceReporter:
    """
    Generates performance reports from trade data
    """

    def __init__(self, trade_tracker):
        """
        Initialize performance reporter

        Args:
            trade_tracker: TradeTracker instance
        """
        self.trade_tracker = trade_tracker

    def generate_report(self) -> Dict:
        """
        Generate comprehensive performance report

        Returns:
            Dictionary with performance metrics
        """
        # Get all trades
        trades_df = self.trade_tracker.get_all_trades()

        if trades_df.empty:
            return {'error': 'No trades to analyze'}

        # Filter closed trades
        closed_df = trades_df[trades_df['status'] == 'closed'].copy()

        if closed_df.empty:
            return {'error': 'No closed trades to analyze'}

        # Calculate metrics
        report = {}

        # Basic stats
        report['total_trades'] = len(closed_df)
        report['open_positions'] = len(trades_df[trades_df['status'] == 'open'])

        # Win/Loss metrics
        closed_df['is_win'] = closed_df['r_multiple'] > 0
        wins = closed_df[closed_df['is_win']]
        losses = closed_df[~closed_df['is_win']]

        report['wins'] = len(wins)
        report['losses'] = len(losses)
        report['win_rate'] = (len(wins) / len(closed_df) * 100) if len(closed_df) > 0 else 0

        # R-metrics
        report['avg_win_r'] = wins['r_multiple'].mean() if len(wins) > 0 else 0
        report['avg_loss_r'] = losses['r_multiple'].mean() if len(losses) > 0 else 0
        report['avg_r'] = closed_df['r_multiple'].mean()
        report['total_r'] = closed_df['r_multiple'].sum()
        report['largest_win_r'] = closed_df['r_multiple'].max()
        report['largest_loss_r'] = closed_df['r_multiple'].min()

        # P/L metrics
        report['total_profit'] = wins['profit_loss'].sum() if len(wins) > 0 else 0
        report['total_loss'] = abs(losses['profit_loss'].sum()) if len(losses) > 0 else 0
        report['net_profit'] = report['total_profit'] - report['total_loss']
        report['profit_factor'] = (report['total_profit'] / report['total_loss']
                                   if report['total_loss'] > 0 else 0)

        # Holding period
        report['avg_holding_days'] = closed_df['holding_period_days'].mean()
        report['min_holding_days'] = closed_df['holding_period_days'].min()
        report['max_holding_days'] = closed_df['holding_period_days'].max()

        # Consecutive wins/losses
        report['max_consecutive_wins'] = self._max_consecutive(closed_df['is_win'])
        report['max_consecutive_losses'] = self._max_consecutive(~closed_df['is_win'])

        # A+ vs Standard comparison
        aplus_trades = closed_df[closed_df['is_aplus'] == 1]
        standard_trades = closed_df[closed_df['is_aplus'] == 0]

        if len(aplus_trades) > 0:
            report['aplus_total'] = len(aplus_trades)
            report['aplus_win_rate'] = (len(aplus_trades[aplus_trades['is_win']]) /
                                       len(aplus_trades) * 100)
            report['aplus_avg_r'] = aplus_trades['r_multiple'].mean()

        if len(standard_trades) > 0:
            report['standard_total'] = len(standard_trades)
            report['standard_win_rate'] = (len(standard_trades[standard_trades['is_win']]) /
                                          len(standard_trades) * 100)
            report['standard_avg_r'] = standard_trades['r_multiple'].mean()

        # Exit reason breakdown
        report['exit_reasons'] = closed_df['exit_reason'].value_counts().to_dict()

        # Best/worst trades
        report['best_trades'] = closed_df.nlargest(5, 'r_multiple')[
            ['ticker', 'entry_date', 'exit_date', 'r_multiple', 'profit_loss']
        ].to_dict('records')

        report['worst_trades'] = closed_df.nsmallest(5, 'r_multiple')[
            ['ticker', 'entry_date', 'exit_date', 'r_multiple', 'profit_loss']
        ].to_dict('records')

        # Time-based analysis
        closed_df['entry_month'] = pd.to_datetime(closed_df['entry_date']).dt.to_period('M')
        monthly_stats = closed_df.groupby('entry_month').agg({
            'r_multiple': ['count', 'mean', 'sum'],
            'profit_loss': 'sum'
        })
        report['monthly_performance'] = monthly_stats.to_dict()

        return report

    def _max_consecutive(self, series: pd.Series) -> int:
        """Calculate maximum consecutive True values"""
        max_consecutive = 0
        current_consecutive = 0

        for value in series:
            if value:
                current_consecutive += 1
                max_consecutive = max(max_consecutive, current_consecutive)
            else:
                current_consecutive = 0

        return max_consecutive

    def print_report(self, report: Dict = None):
        """
        Print formatted performance report

        Args:
            report: Report dictionary (optional, will generate if not provided)
        """
        if report is None:
            report = self.generate_report()

        if 'error' in report:
            print(f"\n{report['error']}\n")
            return

        summary = [
            f"\n{'='*70}",
            f"PERFORMANCE REPORT",
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"{'='*70}",
            f"\nTRADE SUMMARY:",
            f"  Total Closed Trades: {report['total_trades']}",
            f"  Open Positions: {report['open_positions']}",
            f"  Wins: {report['wins']} ({report['win_rate']:.1f}%)",
            f"  Losses: {report['losses']}",
            f"  Max Consecutive Wins: {report['max_consecutive_wins']}",
            f"  Max Consecutive Losses: {report['max_consecutive_losses']}",
            f"\nPROFIT/LOSS:",
            f"  Net Profit: ${report['net_profit']:,.2f}",
            f"  Total Profit: ${report['total_profit']:,.2f}",
            f"  Total Loss: ${report['total_loss']:,.2f}",
            f"  Profit Factor: {report['profit_factor']:.2f}",
            f"\nR-MULTIPLES:",
            f"  Total R: {report['total_r']:.2f}R",
            f"  Average R: {report['avg_r']:.2f}R",
            f"  Average Win: {report['avg_win_r']:.2f}R",
            f"  Average Loss: {report['avg_loss_r']:.2f}R",
            f"  Largest Win: {report['largest_win_r']:.2f}R",
            f"  Largest Loss: {report['largest_loss_r']:.2f}R",
            f"\nHOLDING PERIOD:",
            f"  Average: {report['avg_holding_days']:.1f} days",
            f"  Min: {report['min_holding_days']} days",
            f"  Max: {report['max_holding_days']} days",
        ]

        # A+ vs Standard comparison
        if 'aplus_total' in report and 'standard_total' in report:
            summary.extend([
                f"\nSETUP TYPE COMPARISON:",
                f"  A+ Setups: {report['aplus_total']} trades, "
                f"Win Rate: {report['aplus_win_rate']:.1f}%, "
                f"Avg R: {report['aplus_avg_r']:.2f}R",
                f"  Standard Setups: {report['standard_total']} trades, "
                f"Win Rate: {report['standard_win_rate']:.1f}%, "
                f"Avg R: {report['standard_avg_r']:.2f}R",
            ])

        # Exit reasons
        if 'exit_reasons' in report:
            summary.append(f"\nEXIT REASONS:")
            for reason, count in report['exit_reasons'].items():
                summary.append(f"  {reason}: {count}")

        # Best trades
        summary.append(f"\nTOP 5 TRADES:")
        for i, trade in enumerate(report['best_trades'], 1):
            summary.append(
                f"  {i}. {trade['ticker']}: {trade['r_multiple']:.2f}R "
                f"(${trade['profit_loss']:,.2f}) - "
                f"{trade['entry_date']} to {trade['exit_date']}"
            )

        summary.append(f"{'='*70}\n")

        print("\n".join(summary))

    def export_trades_to_csv(self, filepath: str):
        """Export all trades to CSV"""
        trades_df = self.trade_tracker.get_all_trades()
        trades_df.to_csv(filepath, index=False)
        logger.info(f"Trades exported to {filepath}")

    def get_equity_curve(self) -> pd.DataFrame:
        """Get equity curve data"""
        conn = self.trade_tracker.db_path
        df = pd.read_sql_query(
            'SELECT * FROM performance_snapshots ORDER BY date',
            f'sqlite:///{conn}'
        )
        return df
