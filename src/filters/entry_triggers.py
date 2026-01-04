"""
Entry Trigger Detection
Identifies valid entry signals (breakouts, MA reclaims)
"""

import pandas as pd
from typing import Dict, Tuple, Optional
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class TriggerType(Enum):
    """Entry trigger types"""
    BREAKOUT = "breakout"              # Price breaks above previous day high
    MA_RECLAIM = "ma_reclaim"          # Price reclaims key MA
    NONE = "none"


class EntryTriggerDetector:
    """
    Detects entry triggers for swing trade setups
    """

    def __init__(self, data_fetcher, config: Dict):
        """
        Initialize entry trigger detector

        Args:
            data_fetcher: DataFetcher instance
            config: Configuration dictionary
        """
        self.data_fetcher = data_fetcher
        self.config = config
        self.trigger_config = config.get('entry_triggers', {})

    def check_breakout_trigger(self, ticker: str, df: pd.DataFrame = None) -> Tuple[bool, Dict]:
        """
        Check if price broke out above previous day's high

        Args:
            ticker: Stock symbol
            df: DataFrame with price data (optional)

        Returns:
            Tuple of (is_breakout, details dict)
        """
        if df is None:
            df = self.data_fetcher.get_stock_data(ticker, period="1mo")

        if len(df) < 2:
            return False, {'error': 'Insufficient data'}

        # Get last two days
        latest = df.iloc[-1]
        previous = df.iloc[-2]

        current_price = latest['Close']
        previous_high = previous['High']

        # Breakout if current close > previous day's high
        is_breakout = current_price > previous_high

        # Calculate volume confirmation
        volume_multiplier = self.trigger_config.get('volume_multiplier_breakout', 1.5)
        df['Volume_Avg'] = self.data_fetcher.calculate_volume_avg(df, 20)

        current_volume = latest['Volume']
        avg_volume = latest['Volume_Avg']
        volume_ratio = current_volume / avg_volume if avg_volume > 0 else 0

        volume_confirmed = volume_ratio >= volume_multiplier

        details = {
            'current_price': current_price,
            'previous_high': previous_high,
            'is_breakout': is_breakout,
            'current_volume': current_volume,
            'avg_volume': avg_volume,
            'volume_ratio': volume_ratio,
            'volume_confirmed': volume_confirmed,
            'trigger_type': TriggerType.BREAKOUT.value
        }

        logger.debug(
            f"{ticker} breakout check: Price={current_price:.2f}, "
            f"Previous High={previous_high:.2f}, Breakout={is_breakout}, "
            f"Volume={volume_ratio:.2f}x"
        )

        return is_breakout and volume_confirmed, details

    def check_ma_reclaim_trigger(self, ticker: str, df: pd.DataFrame = None) -> Tuple[bool, Dict]:
        """
        Check if price reclaimed a key moving average

        Args:
            ticker: Stock symbol
            df: DataFrame with price data (optional)

        Returns:
            Tuple of (is_reclaim, details dict)
        """
        if df is None:
            df = self.data_fetcher.get_stock_data(ticker, period="3mo")

        if len(df) < 50:
            return False, {'error': 'Insufficient data'}

        # Calculate key MAs
        key_mas = self.trigger_config.get('key_mas', [20, 50])
        df['SMA_20'] = self.data_fetcher.calculate_sma(df, 20)
        df['SMA_50'] = self.data_fetcher.calculate_sma(df, 50)

        latest = df.iloc[-1]
        previous = df.iloc[-2]

        current_price = latest['Close']
        previous_close = previous['Close']

        reclaim_details = {}
        is_reclaim = False

        # Check each key MA
        for ma_period in key_mas:
            ma_col = f'SMA_{ma_period}'
            if ma_col not in df.columns:
                continue

            current_ma = latest[ma_col]
            previous_ma = previous[ma_col]

            # Reclaim if:
            # - Previous close was below MA
            # - Current close is above MA
            was_below = previous_close < previous_ma
            now_above = current_price > current_ma

            if was_below and now_above:
                is_reclaim = True
                reclaim_details[f'reclaimed_{ma_period}ma'] = True
                reclaim_details[f'{ma_period}ma_value'] = current_ma

                logger.info(
                    f"{ticker} reclaimed {ma_period} MA: "
                    f"Previous={previous_close:.2f} < {previous_ma:.2f}, "
                    f"Current={current_price:.2f} > {current_ma:.2f}"
                )

        details = {
            'current_price': current_price,
            'is_reclaim': is_reclaim,
            'trigger_type': TriggerType.MA_RECLAIM.value,
            **reclaim_details
        }

        return is_reclaim, details

    def detect_trigger(self, ticker: str, df: pd.DataFrame = None) -> Tuple[TriggerType, Dict]:
        """
        Detect any valid entry trigger

        Args:
            ticker: Stock symbol
            df: DataFrame with price data (optional)

        Returns:
            Tuple of (TriggerType, details dict)
        """
        if df is None:
            df = self.data_fetcher.get_stock_data(ticker, period="3mo")

        # Check breakout trigger
        enable_breakout = self.trigger_config.get('enable_breakout_trigger', True)
        if enable_breakout:
            is_breakout, breakout_details = self.check_breakout_trigger(ticker, df)
            if is_breakout:
                return TriggerType.BREAKOUT, breakout_details

        # Check MA reclaim trigger
        enable_ma_reclaim = self.trigger_config.get('enable_ma_reclaim_trigger', True)
        if enable_ma_reclaim:
            is_reclaim, reclaim_details = self.check_ma_reclaim_trigger(ticker, df)
            if is_reclaim:
                return TriggerType.MA_RECLAIM, reclaim_details

        # No trigger detected
        return TriggerType.NONE, {'trigger_type': TriggerType.NONE.value}

    def is_valid_entry_time(self) -> bool:
        """
        Check if current time is within valid entry window
        (avoiding first/last minutes of trading day)

        Returns:
            True if valid entry time
        """
        from datetime import datetime, time

        # Get current time (in ET timezone ideally, but simplified here)
        now = datetime.now().time()

        # Market hours: 9:30 AM - 4:00 PM ET
        market_open = time(9, 30)
        market_close = time(16, 0)

        # Avoid first/last minutes
        avoid_first_min = self.trigger_config.get('avoid_first_minutes', 15)
        avoid_last_min = self.trigger_config.get('avoid_last_minutes', 15)

        entry_start = time(9, 30 + avoid_first_min)
        entry_end = time(16 - avoid_last_min // 60, (60 - avoid_last_min) % 60)

        return entry_start <= now <= entry_end

    def get_trigger_summary(self, ticker: str, trigger_type: TriggerType, details: Dict) -> str:
        """
        Get formatted summary of entry trigger

        Args:
            ticker: Stock symbol
            trigger_type: Type of trigger
            details: Trigger details

        Returns:
            Formatted string
        """
        summary = [f"\nEntry Trigger for {ticker}:"]

        if trigger_type == TriggerType.BREAKOUT:
            summary.append(f"  Type: BREAKOUT")
            summary.append(f"  Price: ${details.get('current_price', 0):.2f}")
            summary.append(f"  Previous High: ${details.get('previous_high', 0):.2f}")
            summary.append(f"  Volume: {details.get('volume_ratio', 0):.2f}x average")
            summary.append(f"  Volume Confirmed: {'✓' if details.get('volume_confirmed') else '✗'}")

        elif trigger_type == TriggerType.MA_RECLAIM:
            summary.append(f"  Type: MA RECLAIM")
            summary.append(f"  Price: ${details.get('current_price', 0):.2f}")
            for key, value in details.items():
                if 'reclaimed' in key and value:
                    ma_period = key.split('_')[1]
                    ma_value = details.get(f'{ma_period}_value', 0)
                    summary.append(f"  Reclaimed {ma_period.upper()}: ${ma_value:.2f}")

        else:
            summary.append(f"  Type: NO TRIGGER")

        return "\n".join(summary)
