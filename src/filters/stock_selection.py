"""
Stock Selection Criteria (Layer 3)
Evaluates individual stocks for entry setup criteria
"""

import pandas as pd
from typing import Dict, Optional, Tuple, List
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class StockSelectionFilter:
    """
    Evaluates stocks against selection criteria:
    - Trend (price > 50 MA, golden cross)
    - RSI range
    - Volume patterns
    - Pullback to support
    """

    def __init__(self, data_fetcher, config: Dict):
        """
        Initialize stock selection filter

        Args:
            data_fetcher: DataFetcher instance
            config: Configuration dictionary
        """
        self.data_fetcher = data_fetcher
        self.config = config
        self.stock_config = config.get('stock_selection', {})

    def check_liquidity(self, ticker: str, info: Dict = None) -> Tuple[bool, Dict]:
        """
        Check if stock meets liquidity requirements

        Args:
            ticker: Stock symbol
            info: Stock info dict (optional, will fetch if not provided)

        Returns:
            Tuple of (meets_requirements, details dict)
        """
        if info is None:
            info = self.data_fetcher.get_stock_info(ticker)

        details = {}

        # Market cap check
        min_market_cap = self.stock_config.get('min_market_cap', 2_000_000_000)
        market_cap = info.get('marketCap', 0)
        meets_market_cap = market_cap >= min_market_cap

        details['market_cap'] = market_cap
        details['min_market_cap'] = min_market_cap
        details['meets_market_cap'] = meets_market_cap

        # Volume check
        df = self.data_fetcher.get_stock_data(ticker, period="1mo")
        if not df.empty:
            avg_volume = df['Volume'].tail(20).mean()
            min_volume = self.stock_config.get('min_avg_volume', 500_000)
            meets_volume = avg_volume >= min_volume

            details['avg_volume_20d'] = avg_volume
            details['min_volume'] = min_volume
            details['meets_volume'] = meets_volume
        else:
            meets_volume = False
            details['meets_volume'] = False

        # Overall
        meets_requirements = meets_market_cap and meets_volume

        logger.debug(
            f"{ticker} liquidity: MarketCap={meets_market_cap}, Volume={meets_volume}"
        )

        return meets_requirements, details

    def check_trend(self, ticker: str, df: pd.DataFrame = None) -> Tuple[bool, Dict]:
        """
        Check if stock is in uptrend

        Args:
            ticker: Stock symbol
            df: DataFrame with price data (optional)

        Returns:
            Tuple of (in_uptrend, details dict)
        """
        if df is None:
            df = self.data_fetcher.get_stock_data(ticker, period="1y")

        if df.empty:
            return False, {'error': 'No data'}

        # Calculate moving averages
        ma_50_period = self.stock_config.get('trend_ma_period', 50)
        ma_200_period = self.stock_config.get('long_term_ma_period', 200)

        df['SMA_50'] = self.data_fetcher.calculate_sma(df, ma_50_period)
        df['SMA_200'] = self.data_fetcher.calculate_sma(df, ma_200_period)

        latest = df.iloc[-1]
        price = latest['Close']
        ma_50 = latest['SMA_50']
        ma_200 = latest['SMA_200']

        # Primary criterion: Price > 50 MA
        above_50ma = price > ma_50

        # Bonus criterion: 50 MA > 200 MA (Golden Cross)
        golden_cross = ma_50 > ma_200 if not pd.isna(ma_200) else False

        # In uptrend if at least price > 50 MA
        in_uptrend = above_50ma

        details = {
            'price': price,
            'ma_50': ma_50,
            'ma_200': ma_200,
            'above_50ma': above_50ma,
            'golden_cross': golden_cross,
            'in_uptrend': in_uptrend
        }

        logger.debug(
            f"{ticker} trend: Price={price:.2f}, 50MA={ma_50:.2f}, "
            f"200MA={ma_200:.2f}, Golden Cross={golden_cross}"
        )

        return in_uptrend, details

    def check_rsi(self, ticker: str, df: pd.DataFrame = None) -> Tuple[bool, Dict]:
        """
        Check if RSI is in acceptable pullback range

        Args:
            ticker: Stock symbol
            df: DataFrame with price data (optional)

        Returns:
            Tuple of (rsi_acceptable, details dict)
        """
        if df is None:
            df = self.data_fetcher.get_stock_data(ticker, period="3mo")

        if df.empty:
            return False, {'error': 'No data'}

        # Calculate RSI
        rsi_period = self.stock_config.get('rsi_period', 14)
        df['RSI'] = self.data_fetcher.calculate_rsi(df, rsi_period)

        latest_rsi = df['RSI'].iloc[-1]

        # Check if RSI in acceptable range
        rsi_min = self.stock_config.get('rsi_min', 35)
        rsi_max = self.stock_config.get('rsi_max', 55)
        rsi_acceptable = rsi_min <= latest_rsi <= rsi_max

        # Check if in optimal range (for A+ setups)
        rsi_optimal_min = self.stock_config.get('rsi_optimal_min', 40)
        rsi_optimal_max = self.stock_config.get('rsi_optimal_max', 50)
        rsi_optimal = rsi_optimal_min <= latest_rsi <= rsi_optimal_max

        details = {
            'rsi': latest_rsi,
            'rsi_min': rsi_min,
            'rsi_max': rsi_max,
            'rsi_acceptable': rsi_acceptable,
            'rsi_optimal': rsi_optimal
        }

        logger.debug(f"{ticker} RSI: {latest_rsi:.2f} (acceptable={rsi_acceptable})")

        return rsi_acceptable, details

    def check_volume_pattern(self, ticker: str, df: pd.DataFrame = None) -> Tuple[bool, Dict]:
        """
        Check volume patterns (contraction during pullback, expansion on breakout)

        Args:
            ticker: Stock symbol
            df: DataFrame with price data (optional)

        Returns:
            Tuple of (volume_ok, details dict)
        """
        if df is None:
            df = self.data_fetcher.get_stock_data(ticker, period="3mo")

        if df.empty:
            return False, {'error': 'No data'}

        # Calculate average volume
        volume_period = self.stock_config.get('volume_avg_period', 20)
        df['Volume_Avg'] = self.data_fetcher.calculate_volume_avg(df, volume_period)

        latest = df.iloc[-1]
        current_volume = latest['Volume']
        avg_volume = latest['Volume_Avg']

        # Check recent volume (last 5 days)
        recent_volumes = df['Volume'].tail(5)
        recent_avg_volumes = df['Volume_Avg'].tail(5)

        # Volume should be contracting during pullback (recent volume < average)
        volume_contracting = (recent_volumes < recent_avg_volumes).sum() >= 3

        # Latest volume relative to average
        volume_ratio = current_volume / avg_volume if avg_volume > 0 else 0

        details = {
            'current_volume': current_volume,
            'avg_volume': avg_volume,
            'volume_ratio': volume_ratio,
            'volume_contracting': volume_contracting
        }

        # Volume pattern is OK if contracting (indicating weak selling pressure)
        volume_ok = volume_contracting

        logger.debug(
            f"{ticker} volume: Current={current_volume:,.0f}, "
            f"Avg={avg_volume:,.0f}, Ratio={volume_ratio:.2f}x"
        )

        return volume_ok, details

    def check_pullback(self, ticker: str, df: pd.DataFrame = None) -> Tuple[bool, Dict]:
        """
        Check if stock has pulled back to support level or MA

        Args:
            ticker: Stock symbol
            df: DataFrame with price data (optional)

        Returns:
            Tuple of (has_pullback, details dict)
        """
        if df is None:
            df = self.data_fetcher.get_stock_data(ticker, period="6mo")

        if df.empty:
            return False, {'error': 'No data'}

        # Calculate MAs
        df['SMA_20'] = self.data_fetcher.calculate_sma(df, 20)
        df['SMA_50'] = self.data_fetcher.calculate_sma(df, 50)

        latest = df.iloc[-1]
        price = latest['Close']
        ma_20 = latest['SMA_20']
        ma_50 = latest['SMA_50']

        # Check distance from MAs
        distance_from_20ma = abs(price - ma_20) / ma_20 * 100 if ma_20 > 0 else 100
        distance_from_50ma = abs(price - ma_50) / ma_50 * 100 if ma_50 > 0 else 100

        # Pullback if price is near (within 2-3%) a key MA
        near_20ma = distance_from_20ma <= 3
        near_50ma = distance_from_50ma <= 2

        # Check if price pulled back from recent high
        recent_high = df['High'].tail(20).max()
        pullback_from_high = ((recent_high - price) / recent_high) * 100

        has_pullback = near_20ma or near_50ma or (pullback_from_high >= 3)

        details = {
            'price': price,
            'ma_20': ma_20,
            'ma_50': ma_50,
            'distance_from_20ma': distance_from_20ma,
            'distance_from_50ma': distance_from_50ma,
            'near_20ma': near_20ma,
            'near_50ma': near_50ma,
            'recent_high': recent_high,
            'pullback_from_high': pullback_from_high,
            'has_pullback': has_pullback
        }

        logger.debug(
            f"{ticker} pullback: From high={pullback_from_high:.1f}%, "
            f"Near 20MA={near_20ma}, Near 50MA={near_50ma}"
        )

        return has_pullback, details

    def check_earnings_blackout(self, ticker: str) -> Tuple[bool, Dict]:
        """
        Check if stock is in earnings blackout period

        Args:
            ticker: Stock symbol

        Returns:
            Tuple of (in_blackout, details dict)
        """
        blackout_days = self.stock_config.get('earnings_blackout_days', 14)

        earnings_df = self.data_fetcher.get_earnings_dates(ticker)

        if earnings_df.empty:
            # No earnings data, assume safe
            return False, {'in_blackout': False, 'reason': 'No earnings data'}

        # Check for upcoming earnings
        today = pd.Timestamp.now()
        blackout_date = today + timedelta(days=blackout_days)

        # Filter for future earnings
        future_earnings = earnings_df[earnings_df.index > today]

        if not future_earnings.empty:
            next_earnings = future_earnings.index[0]
            days_until = (next_earnings - today).days

            in_blackout = days_until <= blackout_days

            details = {
                'in_blackout': in_blackout,
                'next_earnings_date': next_earnings.strftime('%Y-%m-%d'),
                'days_until_earnings': days_until
            }

            logger.debug(
                f"{ticker} earnings: Next on {next_earnings.strftime('%Y-%m-%d')} "
                f"({days_until} days), In blackout={in_blackout}"
            )

            return in_blackout, details

        return False, {'in_blackout': False, 'reason': 'No upcoming earnings found'}

    def evaluate_stock(self, ticker: str) -> Tuple[bool, Dict]:
        """
        Comprehensive evaluation of stock against all selection criteria

        Args:
            ticker: Stock symbol

        Returns:
            Tuple of (meets_criteria, details dict)
        """
        logger.info(f"Evaluating {ticker}...")

        results = {}

        # Get stock info
        info = self.data_fetcher.get_stock_info(ticker)
        results['info'] = info

        # Get price data
        df = self.data_fetcher.get_stock_data(ticker, period="1y")
        if df.empty:
            return False, {'error': 'No price data available'}

        # Run all checks
        meets_liquidity, liquidity_details = self.check_liquidity(ticker, info)
        in_uptrend, trend_details = self.check_trend(ticker, df)
        rsi_ok, rsi_details = self.check_rsi(ticker, df)
        volume_ok, volume_details = self.check_volume_pattern(ticker, df)
        has_pullback, pullback_details = self.check_pullback(ticker, df)
        in_blackout, blackout_details = self.check_earnings_blackout(ticker)

        # Aggregate results
        results['liquidity'] = liquidity_details
        results['trend'] = trend_details
        results['rsi'] = rsi_details
        results['volume'] = volume_details
        results['pullback'] = pullback_details
        results['earnings'] = blackout_details

        # Overall criteria
        meets_criteria = (
            meets_liquidity and
            in_uptrend and
            rsi_ok and
            has_pullback and
            not in_blackout
            # Note: volume_ok is informational, not a hard filter for initial scan
        )

        results['meets_all_criteria'] = meets_criteria
        results['ticker'] = ticker

        logger.info(
            f"{ticker} evaluation: Liquidity={meets_liquidity}, Trend={in_uptrend}, "
            f"RSI={rsi_ok}, Pullback={has_pullback}, Blackout={in_blackout}, "
            f"Overall={meets_criteria}"
        )

        return meets_criteria, results

    def get_stock_summary(self, ticker: str, details: Dict = None) -> str:
        """
        Get formatted summary of stock evaluation

        Args:
            ticker: Stock symbol
            details: Evaluation details (optional)

        Returns:
            Formatted string
        """
        if details is None:
            _, details = self.evaluate_stock(ticker)

        if 'error' in details:
            return f"{ticker}: {details['error']}"

        summary = [
            f"\n{'='*60}",
            f"STOCK EVALUATION: {ticker}",
            f"{'='*60}"
        ]

        # Liquidity
        if 'liquidity' in details:
            liq = details['liquidity']
            summary.append(f"\nLiquidity:")
            summary.append(f"  Market Cap: ${liq.get('market_cap', 0):,.0f} {'✓' if liq.get('meets_market_cap') else '✗'}")
            summary.append(f"  Avg Volume: {liq.get('avg_volume_20d', 0):,.0f} {'✓' if liq.get('meets_volume') else '✗'}")

        # Trend
        if 'trend' in details:
            trend = details['trend']
            summary.append(f"\nTrend:")
            summary.append(f"  Price: ${trend.get('price', 0):.2f}")
            summary.append(f"  50 MA: ${trend.get('ma_50', 0):.2f} {'✓ ABOVE' if trend.get('above_50ma') else '✗ BELOW'}")
            summary.append(f"  200 MA: ${trend.get('ma_200', 0):.2f} {'✓ Golden Cross' if trend.get('golden_cross') else ''}")

        # RSI
        if 'rsi' in details:
            rsi = details['rsi']
            status = "✓ ACCEPTABLE" if rsi.get('rsi_acceptable') else "✗ OUT OF RANGE"
            optimal = " (OPTIMAL)" if rsi.get('rsi_optimal') else ""
            summary.append(f"\nRSI: {rsi.get('rsi', 0):.2f} {status}{optimal}")

        # Pullback
        if 'pullback' in details:
            pb = details['pullback']
            summary.append(f"\nPullback:")
            summary.append(f"  From High: {pb.get('pullback_from_high', 0):.1f}%")
            summary.append(f"  Near 20 MA: {'✓' if pb.get('near_20ma') else '✗'}")
            summary.append(f"  Near 50 MA: {'✓' if pb.get('near_50ma') else '✗'}")

        # Earnings
        if 'earnings' in details:
            earn = details['earnings']
            if earn.get('in_blackout'):
                summary.append(f"\n⚠ EARNINGS BLACKOUT: {earn.get('days_until_earnings', 0)} days until earnings")
            else:
                summary.append(f"\n✓ No earnings blackout")

        # Overall
        overall = "✓ MEETS CRITERIA" if details.get('meets_all_criteria') else "✗ DOES NOT MEET CRITERIA"
        summary.append(f"\n{overall}")
        summary.append(f"{'='*60}\n")

        return "\n".join(summary)
