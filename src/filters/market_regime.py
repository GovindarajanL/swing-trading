"""
Market Regime Filter (Layer 1)
Determines if market conditions are favorable for trading based on SPY/QQQ vs 50 MA
"""

import pandas as pd
from typing import Dict, Tuple, List
from enum import Enum
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class RegimeState(Enum):
    """Market regime states"""
    BULLISH = "bullish"     # Both SPY and QQQ > 50 MA
    MIXED = "mixed"         # One of SPY or QQQ > 50 MA
    BEARISH = "bearish"     # Both SPY and QQQ < 50 MA


class MarketRegimeFilter:
    """
    Evaluates market regime based on major indices vs their 50-day moving averages
    """

    def __init__(self, data_fetcher, config: Dict):
        """
        Initialize market regime filter

        Args:
            data_fetcher: DataFetcher instance
            config: Configuration dictionary
        """
        self.data_fetcher = data_fetcher
        self.config = config
        self.indices = config.get('market_regime', {}).get('indices', ['SPY', 'QQQ'])
        self.ma_period = config.get('market_regime', {}).get('ma_period', 50)

    def get_regime(self, date: str = None) -> Tuple[RegimeState, Dict]:
        """
        Determine current market regime

        Args:
            date: Date to check (YYYY-MM-DD), defaults to latest

        Returns:
            Tuple of (RegimeState, details dict)
        """
        regime_details = {}
        indices_above_ma = 0

        for index in self.indices:
            # Fetch data
            df = self.data_fetcher.get_stock_data(index, period="6mo")

            if df.empty:
                logger.warning(f"No data for {index}")
                continue

            # Calculate 50 MA
            df['SMA_50'] = self.data_fetcher.calculate_sma(df, self.ma_period)

            # Get latest or specific date
            if date:
                try:
                    row = df.loc[date]
                except KeyError:
                    # Get closest date
                    row = df.iloc[-1]
            else:
                row = df.iloc[-1]

            current_price = row['Close']
            ma_50 = row['SMA_50']

            is_above_ma = current_price > ma_50
            if is_above_ma:
                indices_above_ma += 1

            regime_details[index] = {
                'price': current_price,
                'ma_50': ma_50,
                'above_ma': is_above_ma,
                'date': row.name.strftime('%Y-%m-%d') if hasattr(row.name, 'strftime') else str(row.name)
            }

        # Determine regime state
        if indices_above_ma == len(self.indices):
            regime = RegimeState.BULLISH
        elif indices_above_ma == 0:
            regime = RegimeState.BEARISH
        else:
            regime = RegimeState.MIXED

        regime_details['regime'] = regime.value
        regime_details['indices_count'] = len(self.indices)
        regime_details['indices_above_ma'] = indices_above_ma

        logger.info(f"Market regime: {regime.value} ({indices_above_ma}/{len(self.indices)} indices above 50 MA)")

        return regime, regime_details

    def get_risk_multiplier(self, regime: RegimeState = None) -> float:
        """
        Get risk multiplier based on market regime

        Args:
            regime: RegimeState (if None, will determine current regime)

        Returns:
            Risk multiplier (0.5, 1.0, etc.)
        """
        if regime is None:
            regime, _ = self.get_regime()

        regime_risk = self.config.get('risk', {}).get('regime_risk', {})

        multipliers = {
            RegimeState.BULLISH: regime_risk.get('bullish', 1.0),
            RegimeState.MIXED: regime_risk.get('mixed', 0.5),
            RegimeState.BEARISH: regime_risk.get('bearish', 0.5)
        }

        return multipliers.get(regime, 1.0)

    def is_trading_allowed(self, regime: RegimeState = None) -> bool:
        """
        Check if new trades are allowed in current regime

        Args:
            regime: RegimeState (if None, will determine current regime)

        Returns:
            True if trading allowed, False otherwise
        """
        if regime is None:
            regime, _ = self.get_regime()

        # You can configure this - by default allow trading in all regimes
        # but with reduced risk in mixed/bearish
        # Set bearish multiplier to 0 in config to disable trading
        multiplier = self.get_risk_multiplier(regime)
        return multiplier > 0

    def get_regime_summary(self) -> str:
        """
        Get formatted summary of current market regime

        Returns:
            Formatted string with regime details
        """
        regime, details = self.get_regime()

        summary = [
            f"\n{'='*60}",
            f"MARKET REGIME: {regime.value.upper()}",
            f"{'='*60}"
        ]

        for index in self.indices:
            if index in details:
                info = details[index]
                status = "✓ ABOVE" if info['above_ma'] else "✗ BELOW"
                summary.append(
                    f"{index}: ${info['price']:.2f} {status} 50 MA (${info['ma_50']:.2f})"
                )

        summary.append(f"\nRisk Multiplier: {self.get_risk_multiplier(regime):.2f}x")
        summary.append(f"Trading Allowed: {'YES' if self.is_trading_allowed(regime) else 'NO'}")
        summary.append(f"{'='*60}\n")

        return "\n".join(summary)
