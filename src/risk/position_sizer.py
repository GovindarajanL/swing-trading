"""
Position Sizing and Risk Management
Calculates position sizes based on account value and risk parameters
"""

import pandas as pd
from typing import Dict, Tuple, Optional
import logging

logger = logging.getLogger(__name__)


class PositionSizer:
    """
    Calculates position sizes based on risk management rules
    """

    def __init__(self, data_fetcher, config: Dict, account_value: float):
        """
        Initialize position sizer

        Args:
            data_fetcher: DataFetcher instance
            config: Configuration dictionary
            account_value: Current account value
        """
        self.data_fetcher = data_fetcher
        self.config = config
        self.account_value = account_value

    def calculate_position_size(self,
                                ticker: str,
                                entry_price: float,
                                stop_loss_price: float,
                                risk_pct: float = None,
                                is_aplus: bool = False) -> Tuple[int, Dict]:
        """
        Calculate position size based on risk

        Args:
            ticker: Stock symbol
            entry_price: Entry price
            stop_loss_price: Stop loss price
            risk_pct: Risk percentage (optional, uses default if None)
            is_aplus: Whether this is an A+ setup

        Returns:
            Tuple of (shares, details dict)
        """
        # Determine risk percentage
        if risk_pct is None:
            if is_aplus:
                risk_pct = self.config.get('risk', {}).get('aplus_risk_pct', 2.0)
            else:
                risk_pct = self.config.get('risk', {}).get('standard_risk_pct', 1.0)

        # Calculate risk amount in dollars
        risk_amount = self.account_value * (risk_pct / 100)

        # Calculate risk per share
        risk_per_share = abs(entry_price - stop_loss_price)

        if risk_per_share == 0:
            logger.error(f"Risk per share is zero for {ticker}")
            return 0, {'error': 'Invalid stop loss'}

        # Calculate shares
        shares = int(risk_amount / risk_per_share)

        # Calculate position value
        position_value = shares * entry_price

        # Calculate position as % of account
        position_pct = (position_value / self.account_value) * 100

        details = {
            'ticker': ticker,
            'entry_price': entry_price,
            'stop_loss_price': stop_loss_price,
            'risk_pct': risk_pct,
            'risk_amount': risk_amount,
            'risk_per_share': risk_per_share,
            'shares': shares,
            'position_value': position_value,
            'position_pct': position_pct,
            'is_aplus': is_aplus
        }

        logger.info(
            f"{ticker} position sizing: {shares} shares @ ${entry_price:.2f}, "
            f"Risk=${risk_amount:.2f} ({risk_pct}%), "
            f"Stop=${stop_loss_price:.2f}"
        )

        return shares, details

    def calculate_atr_stop(self,
                          ticker: str,
                          swing_low: float,
                          df: pd.DataFrame = None,
                          atr_multiplier: float = None) -> Tuple[float, Dict]:
        """
        Calculate ATR-based stop loss

        Args:
            ticker: Stock symbol
            swing_low: Swing low price from pullback
            df: DataFrame with price data (optional)
            atr_multiplier: ATR multiplier (optional, uses config default)

        Returns:
            Tuple of (stop_price, details dict)
        """
        if df is None:
            df = self.data_fetcher.get_stock_data(ticker, period="3mo")

        if df.empty:
            return 0, {'error': 'No data'}

        # Calculate ATR
        atr_period = self.config.get('stop_loss', {}).get('atr_period', 14)
        df['ATR'] = self.data_fetcher.calculate_atr(df, atr_period)

        latest_atr = df['ATR'].iloc[-1]

        # Get ATR multiplier
        if atr_multiplier is None:
            atr_multiplier = self.config.get('stop_loss', {}).get('atr_multiplier', 1.0)

        # Calculate stop: swing low - (ATR multiplier × ATR)
        stop_price = swing_low - (atr_multiplier * latest_atr)

        details = {
            'ticker': ticker,
            'swing_low': swing_low,
            'atr': latest_atr,
            'atr_period': atr_period,
            'atr_multiplier': atr_multiplier,
            'stop_price': stop_price,
            'stop_distance': swing_low - stop_price
        }

        logger.info(
            f"{ticker} ATR stop: Swing Low=${swing_low:.2f}, "
            f"ATR={latest_atr:.2f}, Stop=${stop_price:.2f}"
        )

        return stop_price, details

    def calculate_profit_targets(self,
                                 entry_price: float,
                                 stop_loss_price: float,
                                 target1_r: float = None) -> Dict:
        """
        Calculate profit targets

        Args:
            entry_price: Entry price
            stop_loss_price: Stop loss price
            target1_r: R-multiple for Target 1 (optional, uses config default)

        Returns:
            Dictionary with target prices
        """
        # Calculate initial risk (1R)
        risk_per_share = abs(entry_price - stop_loss_price)

        # Get target 1 R-multiple
        if target1_r is None:
            target1_r = self.config.get('exit_strategy', {}).get('target1_r_multiple', 2.0)

        # Calculate Target 1
        target1_price = entry_price + (target1_r * risk_per_share)

        targets = {
            'entry_price': entry_price,
            'stop_loss_price': stop_loss_price,
            'risk_per_share': risk_per_share,
            'target1_r': target1_r,
            'target1_price': target1_price,
            'target1_distance': target1_price - entry_price
        }

        logger.info(
            f"Profit targets: Entry=${entry_price:.2f}, "
            f"Stop=${stop_loss_price:.2f}, "
            f"Target 1={target1_r}R @ ${target1_price:.2f}"
        )

        return targets

    def check_portfolio_limits(self,
                              ticker: str,
                              sector: str,
                              current_positions: list) -> Tuple[bool, Dict]:
        """
        Check if adding this position would violate portfolio limits

        Args:
            ticker: Stock symbol
            sector: Sector name
            current_positions: List of current positions

        Returns:
            Tuple of (allowed, details dict)
        """
        # Count current positions
        total_positions = len(current_positions)
        max_positions = self.config.get('account', {}).get('max_concurrent_positions', 10)

        # Count positions in same sector
        sector_positions = sum(1 for pos in current_positions if pos.get('sector') == sector)
        max_sector_concentration = self.config.get('account', {}).get('max_sector_concentration', 3)

        # Check limits
        within_position_limit = total_positions < max_positions
        within_sector_limit = sector_positions < max_sector_concentration

        allowed = within_position_limit and within_sector_limit

        details = {
            'ticker': ticker,
            'sector': sector,
            'total_positions': total_positions,
            'max_positions': max_positions,
            'within_position_limit': within_position_limit,
            'sector_positions': sector_positions,
            'max_sector_concentration': max_sector_concentration,
            'within_sector_limit': within_sector_limit,
            'allowed': allowed
        }

        if not allowed:
            if not within_position_limit:
                logger.warning(
                    f"Portfolio limit reached: {total_positions}/{max_positions} positions"
                )
            if not within_sector_limit:
                logger.warning(
                    f"Sector limit reached for {sector}: "
                    f"{sector_positions}/{max_sector_concentration} positions"
                )

        return allowed, details

    def check_drawdown_limits(self, peak_value: float) -> Tuple[str, Dict]:
        """
        Check drawdown level and determine appropriate action

        Args:
            peak_value: Peak account value

        Returns:
            Tuple of (status, details dict)
            status: 'normal', 'reduced', 'halt'
        """
        drawdown_pct = ((peak_value - self.account_value) / peak_value) * 100

        thresholds = self.config.get('risk', {}).get('drawdown_thresholds', {})
        normal_threshold = thresholds.get('normal', 10)
        reduced_threshold = thresholds.get('reduced', 15)
        halt_threshold = thresholds.get('halt', 15)

        if drawdown_pct <= normal_threshold:
            status = 'normal'
            action = 'Normal operations: 1-2% risk per trade'
        elif drawdown_pct <= reduced_threshold:
            status = 'reduced'
            action = 'Reduced risk: 0.5% risk per trade until recovery'
        else:
            status = 'halt'
            action = 'HALT new entries; manage existing positions only'

        details = {
            'current_value': self.account_value,
            'peak_value': peak_value,
            'drawdown_pct': drawdown_pct,
            'status': status,
            'action': action
        }

        if status != 'normal':
            logger.warning(
                f"Drawdown alert: {drawdown_pct:.1f}% - {action}"
            )

        return status, details

    def get_position_summary(self, ticker: str, shares: int, details: Dict) -> str:
        """
        Get formatted summary of position sizing

        Args:
            ticker: Stock symbol
            shares: Number of shares
            details: Position details

        Returns:
            Formatted string
        """
        summary = [
            f"\n{'='*60}",
            f"POSITION SIZING: {ticker}",
            f"{'='*60}",
            f"Entry Price: ${details.get('entry_price', 0):.2f}",
            f"Stop Loss: ${details.get('stop_loss_price', 0):.2f}",
            f"Risk per Share: ${details.get('risk_per_share', 0):.2f}",
            f"",
            f"Account Value: ${self.account_value:,.2f}",
            f"Risk %: {details.get('risk_pct', 0):.2f}%",
            f"Risk Amount: ${details.get('risk_amount', 0):.2f}",
            f"",
            f"Shares to Buy: {shares}",
            f"Position Value: ${details.get('position_value', 0):,.2f}",
            f"Position %: {details.get('position_pct', 0):.2f}%",
            f"",
            f"Setup Type: {'A+ Setup (2% risk)' if details.get('is_aplus') else 'Standard (1% risk)'}",
            f"{'='*60}\n"
        ]

        return "\n".join(summary)
