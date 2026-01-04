"""
A+ Setup Criteria Evaluator
Determines if a setup qualifies as A+ (2% risk vs 1% standard risk)
"""

import pandas as pd
from typing import Dict, List
import logging

logger = logging.getLogger(__name__)


class APlusCriteriaEvaluator:
    """
    Evaluates stocks against A+ criteria
    Must meet at least 4 of 7 criteria for A+ designation
    """

    def __init__(self, data_fetcher, config: Dict):
        """
        Initialize A+ criteria evaluator

        Args:
            data_fetcher: DataFetcher instance
            config: Configuration dictionary
        """
        self.data_fetcher = data_fetcher
        self.config = config
        self.aplus_config = config.get('aplus_criteria', {})
        self.min_criteria = self.aplus_config.get('min_criteria_met', 4)

    def check_bounce_off_50ma(self, ticker: str, df: pd.DataFrame = None) -> bool:
        """
        Criterion 1: Stock bouncing precisely off 50-day MA (within 2% of MA)

        Args:
            ticker: Stock symbol
            df: DataFrame with price data (optional)

        Returns:
            True if criterion met
        """
        if df is None:
            df = self.data_fetcher.get_stock_data(ticker, period="6mo")

        if df.empty:
            return False

        df['SMA_50'] = self.data_fetcher.calculate_sma(df, 50)
        latest = df.iloc[-1]

        price = latest['Close']
        ma_50 = latest['SMA_50']

        tolerance_pct = self.aplus_config.get('criteria', {}).get('bounce_off_50ma_tolerance_pct', 2.0)
        distance_pct = abs(price - ma_50) / ma_50 * 100

        meets_criterion = distance_pct <= tolerance_pct

        logger.debug(
            f"{ticker} Criterion 1 (Bounce off 50MA): "
            f"Distance={distance_pct:.2f}% {'✓' if meets_criterion else '✗'}"
        )

        return meets_criterion

    def check_golden_cross(self, ticker: str, df: pd.DataFrame = None) -> bool:
        """
        Criterion 2: 50-day MA > 200-day MA (Stage 2 uptrend confirmed)

        Args:
            ticker: Stock symbol
            df: DataFrame with price data (optional)

        Returns:
            True if criterion met
        """
        if df is None:
            df = self.data_fetcher.get_stock_data(ticker, period="1y")

        if df.empty or len(df) < 200:
            return False

        df['SMA_50'] = self.data_fetcher.calculate_sma(df, 50)
        df['SMA_200'] = self.data_fetcher.calculate_sma(df, 200)

        latest = df.iloc[-1]
        ma_50 = latest['SMA_50']
        ma_200 = latest['SMA_200']

        meets_criterion = ma_50 > ma_200 if not pd.isna(ma_200) else False

        logger.debug(
            f"{ticker} Criterion 2 (Golden Cross): "
            f"50MA={ma_50:.2f}, 200MA={ma_200:.2f} {'✓' if meets_criterion else '✗'}"
        )

        return meets_criterion

    def check_sector_outperformance(self, sector: str, sector_strength_filter) -> bool:
        """
        Criterion 3: Sector ETF outperforming SPY by >3% over 20 days

        Args:
            sector: Sector name
            sector_strength_filter: SectorStrengthFilter instance

        Returns:
            True if criterion met
        """
        min_outperformance = self.aplus_config.get('criteria', {}).get('sector_outperformance_min_pct', 3.0)

        is_strong, details = sector_strength_filter.is_sector_strong(sector)

        if 'outperformance' in details:
            outperformance = details['outperformance']
            meets_criterion = outperformance > min_outperformance

            logger.debug(
                f"Criterion 3 (Sector Outperformance): "
                f"{sector} outperforms SPY by {outperformance:.2f}% {'✓' if meets_criterion else '✗'}"
            )

            return meets_criterion

        return False

    def check_rsi_optimal_range(self, ticker: str, df: pd.DataFrame = None) -> bool:
        """
        Criterion 4: RSI between 40-50 (optimal pullback zone)

        Args:
            ticker: Stock symbol
            df: DataFrame with price data (optional)

        Returns:
            True if criterion met
        """
        if df is None:
            df = self.data_fetcher.get_stock_data(ticker, period="3mo")

        if df.empty:
            return False

        df['RSI'] = self.data_fetcher.calculate_rsi(df, 14)
        latest_rsi = df['RSI'].iloc[-1]

        rsi_range = self.aplus_config.get('criteria', {}).get('rsi_optimal_range', [40, 50])
        rsi_min, rsi_max = rsi_range

        meets_criterion = rsi_min <= latest_rsi <= rsi_max

        logger.debug(
            f"{ticker} Criterion 4 (RSI Optimal): "
            f"RSI={latest_rsi:.2f} {'✓' if meets_criterion else '✗'}"
        )

        return meets_criterion

    def check_strong_volume(self, ticker: str, df: pd.DataFrame = None) -> bool:
        """
        Criterion 5: Entry day volume >2× 20-day average (strong confirmation)

        Args:
            ticker: Stock symbol
            df: DataFrame with price data (optional)

        Returns:
            True if criterion met
        """
        if df is None:
            df = self.data_fetcher.get_stock_data(ticker, period="3mo")

        if df.empty:
            return False

        df['Volume_Avg'] = self.data_fetcher.calculate_volume_avg(df, 20)
        latest = df.iloc[-1]

        current_volume = latest['Volume']
        avg_volume = latest['Volume_Avg']
        volume_ratio = current_volume / avg_volume if avg_volume > 0 else 0

        min_volume_multiplier = self.aplus_config.get('criteria', {}).get('volume_multiplier_min', 2.0)
        meets_criterion = volume_ratio >= min_volume_multiplier

        logger.debug(
            f"{ticker} Criterion 5 (Strong Volume): "
            f"Volume={volume_ratio:.2f}x {'✓' if meets_criterion else '✗'}"
        )

        return meets_criterion

    def check_near_52week_high(self, ticker: str, df: pd.DataFrame = None) -> bool:
        """
        Criterion 6: Stock within 10% of 52-week high (relative strength)

        Args:
            ticker: Stock symbol
            df: DataFrame with price data (optional)

        Returns:
            True if criterion met
        """
        if df is None:
            df = self.data_fetcher.get_stock_data(ticker, period="1y")

        if df.empty:
            return False

        current_price = df['Close'].iloc[-1]
        week_52_high = self.data_fetcher.get_52_week_high(df)

        distance_pct = ((week_52_high - current_price) / week_52_high) * 100
        max_distance = self.aplus_config.get('criteria', {}).get('distance_from_52wk_high_pct', 10.0)

        meets_criterion = distance_pct <= max_distance

        logger.debug(
            f"{ticker} Criterion 6 (Near 52-Week High): "
            f"Distance={distance_pct:.2f}% from high {'✓' if meets_criterion else '✗'}"
        )

        return meets_criterion

    def check_earnings_beat(self, ticker: str) -> bool:
        """
        Criterion 7: Recent earnings beat with positive forward guidance
        (Requires manual verification - this is a placeholder)

        Args:
            ticker: Stock symbol

        Returns:
            True if criterion met (requires manual input)
        """
        # This criterion requires manual verification
        # In a full implementation, you could integrate with earnings APIs
        # For now, return False as default

        logger.debug(
            f"{ticker} Criterion 7 (Earnings Beat): Requires manual verification ✗"
        )

        return False

    def evaluate_aplus_criteria(self,
                                ticker: str,
                                sector: str,
                                sector_strength_filter,
                                df: pd.DataFrame = None) -> Tuple[bool, Dict]:
        """
        Evaluate all A+ criteria for a stock

        Args:
            ticker: Stock symbol
            sector: Sector name
            sector_strength_filter: SectorStrengthFilter instance
            df: DataFrame with price data (optional)

        Returns:
            Tuple of (is_aplus, details dict)
        """
        if df is None:
            df = self.data_fetcher.get_stock_data(ticker, period="1y")

        criteria_results = {}

        # Check all 7 criteria
        criteria_results['1_bounce_off_50ma'] = self.check_bounce_off_50ma(ticker, df)
        criteria_results['2_golden_cross'] = self.check_golden_cross(ticker, df)
        criteria_results['3_sector_outperformance'] = self.check_sector_outperformance(
            sector, sector_strength_filter
        )
        criteria_results['4_rsi_optimal'] = self.check_rsi_optimal_range(ticker, df)
        criteria_results['5_strong_volume'] = self.check_strong_volume(ticker, df)
        criteria_results['6_near_52wk_high'] = self.check_near_52week_high(ticker, df)
        criteria_results['7_earnings_beat'] = self.check_earnings_beat(ticker)

        # Count criteria met
        criteria_met = sum(criteria_results.values())
        is_aplus = criteria_met >= self.min_criteria

        details = {
            'ticker': ticker,
            'sector': sector,
            'criteria_results': criteria_results,
            'criteria_met': criteria_met,
            'min_criteria_required': self.min_criteria,
            'is_aplus': is_aplus
        }

        logger.info(
            f"{ticker} A+ evaluation: {criteria_met}/{len(criteria_results)} criteria met. "
            f"A+ Setup: {'YES' if is_aplus else 'NO'}"
        )

        return is_aplus, details

    def get_aplus_summary(self, ticker: str, details: Dict) -> str:
        """
        Get formatted summary of A+ criteria evaluation

        Args:
            ticker: Stock symbol
            details: Evaluation details

        Returns:
            Formatted string
        """
        summary = [
            f"\n{'='*60}",
            f"A+ SETUP EVALUATION: {ticker}",
            f"{'='*60}",
            f"\nCriteria Results:"
        ]

        criteria_names = {
            '1_bounce_off_50ma': '1. Bounce off 50 MA (within 2%)',
            '2_golden_cross': '2. Golden Cross (50 MA > 200 MA)',
            '3_sector_outperformance': '3. Sector Outperforms SPY >3%',
            '4_rsi_optimal': '4. RSI in Optimal Range (40-50)',
            '5_strong_volume': '5. Strong Volume (>2x average)',
            '6_near_52wk_high': '6. Near 52-Week High (<10%)',
            '7_earnings_beat': '7. Earnings Beat w/ Guidance'
        }

        criteria_results = details.get('criteria_results', {})
        for key, name in criteria_names.items():
            status = '✓' if criteria_results.get(key, False) else '✗'
            summary.append(f"  {status} {name}")

        criteria_met = details.get('criteria_met', 0)
        min_required = details.get('min_criteria_required', 4)
        is_aplus = details.get('is_aplus', False)

        summary.append(f"\nCriteria Met: {criteria_met}/{len(criteria_results)}")
        summary.append(f"Minimum Required: {min_required}")
        summary.append(f"\n{'✓ A+ SETUP - Use 2% risk' if is_aplus else '✗ Standard Setup - Use 1% risk'}")
        summary.append(f"{'='*60}\n")

        return "\n".join(summary)
