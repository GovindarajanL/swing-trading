"""
Sector Strength Filter (Layer 2)
Evaluates sector strength and relative performance vs SPY
"""

import pandas as pd
from typing import Dict, Optional, Tuple
import logging

logger = logging.getLogger(__name__)


class SectorStrengthFilter:
    """
    Evaluates whether a stock's sector is strong enough for trading
    """

    def __init__(self, data_fetcher, config: Dict):
        """
        Initialize sector strength filter

        Args:
            data_fetcher: DataFetcher instance
            config: Configuration dictionary
        """
        self.data_fetcher = data_fetcher
        self.config = config
        self.sector_etfs = config.get('sector_strength', {}).get('sector_etfs', {})
        self.ma_period = config.get('sector_strength', {}).get('ma_period', 50)
        self.outperformance_period = config.get('sector_strength', {}).get('outperformance_period', 20)
        self.min_outperformance = config.get('sector_strength', {}).get('minimum_outperformance', 0)

    def get_sector_etf(self, sector: str) -> Optional[str]:
        """
        Get sector ETF ticker for a given sector

        Args:
            sector: Sector name

        Returns:
            ETF ticker or None
        """
        return self.sector_etfs.get(sector)

    def is_sector_strong(self, sector: str, date: str = None) -> Tuple[bool, Dict]:
        """
        Check if sector meets strength criteria

        Args:
            sector: Sector name
            date: Date to check (YYYY-MM-DD), defaults to latest

        Returns:
            Tuple of (is_strong, details dict)
        """
        sector_etf = self.get_sector_etf(sector)

        if not sector_etf:
            logger.warning(f"No ETF mapping for sector: {sector}")
            return False, {'error': 'No ETF mapping'}

        # Fetch sector ETF data
        sector_df = self.data_fetcher.get_stock_data(sector_etf, period="6mo")
        if sector_df.empty:
            logger.warning(f"No data for sector ETF: {sector_etf}")
            return False, {'error': 'No data'}

        # Fetch SPY data for comparison
        spy_df = self.data_fetcher.get_stock_data('SPY', period="6mo")
        if spy_df.empty:
            logger.warning("No data for SPY")
            return False, {'error': 'No SPY data'}

        # Calculate 50 MA for sector ETF
        sector_df['SMA_50'] = self.data_fetcher.calculate_sma(sector_df, self.ma_period)

        # Get latest or specific date
        if date:
            try:
                sector_row = sector_df.loc[date]
            except KeyError:
                sector_row = sector_df.iloc[-1]
        else:
            sector_row = sector_df.iloc[-1]

        # Check if sector ETF > 50 MA (Primary criterion)
        sector_price = sector_row['Close']
        sector_ma_50 = sector_row['SMA_50']
        above_50ma = sector_price > sector_ma_50

        # Calculate 20-day performance for sector and SPY (Secondary criterion)
        current_date_idx = sector_df.index.get_loc(sector_row.name)
        lookback_idx = max(0, current_date_idx - self.outperformance_period)

        sector_price_20d_ago = sector_df.iloc[lookback_idx]['Close']
        sector_return_20d = ((sector_price - sector_price_20d_ago) / sector_price_20d_ago) * 100

        # Get SPY return for same period
        try:
            spy_current = spy_df.loc[sector_row.name]['Close']
            spy_20d_ago = spy_df.iloc[lookback_idx]['Close']
            spy_return_20d = ((spy_current - spy_20d_ago) / spy_20d_ago) * 100
        except Exception as e:
            logger.warning(f"Error calculating SPY return: {e}")
            spy_return_20d = 0

        outperformance = sector_return_20d - spy_return_20d
        is_outperforming = outperformance > self.min_outperformance

        # Overall strength: Must meet BOTH criteria
        is_strong = above_50ma and is_outperforming

        details = {
            'sector': sector,
            'etf': sector_etf,
            'price': sector_price,
            'ma_50': sector_ma_50,
            'above_50ma': above_50ma,
            'sector_return_20d': sector_return_20d,
            'spy_return_20d': spy_return_20d,
            'outperformance': outperformance,
            'is_outperforming': is_outperforming,
            'is_strong': is_strong,
            'date': sector_row.name.strftime('%Y-%m-%d') if hasattr(sector_row.name, 'strftime') else str(sector_row.name)
        }

        logger.info(
            f"Sector {sector} ({sector_etf}): "
            f"Above 50MA={above_50ma}, Outperformance={outperformance:.2f}%, Strong={is_strong}"
        )

        return is_strong, details

    def get_strongest_sectors(self, min_count: int = 5) -> list:
        """
        Get list of strongest sectors ranked by outperformance

        Args:
            min_count: Minimum number of sectors to return

        Returns:
            List of (sector, outperformance) tuples, sorted by strength
        """
        sector_rankings = []

        for sector in self.sector_etfs.keys():
            is_strong, details = self.is_sector_strong(sector)

            if 'outperformance' in details:
                sector_rankings.append({
                    'sector': sector,
                    'etf': details['etf'],
                    'outperformance': details['outperformance'],
                    'is_strong': is_strong,
                    'above_50ma': details['above_50ma']
                })

        # Sort by outperformance
        sector_rankings.sort(key=lambda x: x['outperformance'], reverse=True)

        return sector_rankings

    def get_sector_summary(self, sector: str) -> str:
        """
        Get formatted summary for a sector

        Args:
            sector: Sector name

        Returns:
            Formatted string with sector details
        """
        is_strong, details = self.is_sector_strong(sector)

        if 'error' in details:
            return f"Sector {sector}: {details['error']}"

        summary = [
            f"\nSector: {sector} ({details['etf']})",
            f"Price: ${details['price']:.2f}",
            f"50 MA: ${details['ma_50']:.2f} - {'✓ ABOVE' if details['above_50ma'] else '✗ BELOW'}",
            f"20-day Return: {details['sector_return_20d']:.2f}%",
            f"SPY 20-day Return: {details['spy_return_20d']:.2f}%",
            f"Outperformance: {details['outperformance']:.2f}%",
            f"Status: {'✓ STRONG' if is_strong else '✗ WEAK'}"
        ]

        return "\n".join(summary)

    def get_all_sectors_summary(self) -> str:
        """
        Get formatted summary of all sectors

        Returns:
            Formatted string with all sectors ranked
        """
        rankings = self.get_strongest_sectors()

        summary = [
            f"\n{'='*70}",
            f"SECTOR STRENGTH RANKINGS",
            f"{'='*70}",
            f"{'Sector':<25} {'ETF':<6} {'50MA':<6} {'Outperf':<10} {'Status':<10}"
        ]

        for rank in rankings:
            ma_status = "✓" if rank['above_50ma'] else "✗"
            strong_status = "STRONG" if rank['is_strong'] else "WEAK"
            summary.append(
                f"{rank['sector']:<25} {rank['etf']:<6} {ma_status:<6} "
                f"{rank['outperformance']:>8.2f}% {strong_status:<10}"
            )

        summary.append(f"{'='*70}\n")

        return "\n".join(summary)
