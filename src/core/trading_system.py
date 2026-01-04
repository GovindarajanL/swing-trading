"""
Core Trading System
Integrates all filters, risk management, and trade execution
"""

import yaml
import logging
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from datetime import datetime
import pandas as pd

from src.data.data_fetcher import DataFetcher
from src.filters.market_regime import MarketRegimeFilter, RegimeState
from src.filters.sector_strength import SectorStrengthFilter
from src.filters.stock_selection import StockSelectionFilter
from src.filters.entry_triggers import EntryTriggerDetector, TriggerType
from src.filters.aplus_criteria import APlusCriteriaEvaluator
from src.risk.position_sizer import PositionSizer

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class TradingSystem:
    """
    Main trading system that integrates all components
    """

    def __init__(self, config_path: str = "config/config.yaml", account_value: float = None):
        """
        Initialize trading system

        Args:
            config_path: Path to configuration file
            account_value: Current account value (uses config default if None)
        """
        # Load configuration
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)

        # Set account value
        if account_value is None:
            account_value = self.config.get('account', {}).get('initial_value', 100000)
        self.account_value = account_value
        self.peak_value = account_value

        # Initialize components
        logger.info("Initializing trading system...")

        self.data_fetcher = DataFetcher(
            cache_dir=self.config.get('data', {}).get('cache_dir', 'data/cache'),
            cache_enabled=self.config.get('data', {}).get('cache_enabled', True)
        )

        self.market_regime = MarketRegimeFilter(self.data_fetcher, self.config)
        self.sector_strength = SectorStrengthFilter(self.data_fetcher, self.config)
        self.stock_selection = StockSelectionFilter(self.data_fetcher, self.config)
        self.entry_detector = EntryTriggerDetector(self.data_fetcher, self.config)
        self.aplus_evaluator = APlusCriteriaEvaluator(self.data_fetcher, self.config)
        self.position_sizer = PositionSizer(self.data_fetcher, self.config, account_value)

        # Track open positions
        self.open_positions = []

        logger.info("Trading system initialized successfully")

    def scan_for_setups(self, universe: List[str] = None, date: str = None) -> List[Dict]:
        """
        Scan universe of stocks for valid trading setups

        Args:
            universe: List of stock symbols to scan (optional)
            date: Date to scan for (YYYY-MM-DD), defaults to latest

        Returns:
            List of dictionaries with setup details
        """
        logger.info("Starting market scan...")

        # Check market regime first
        regime, regime_details = self.market_regime.get_regime(date)
        logger.info(f"Market regime: {regime.value}")

        if not self.market_regime.is_trading_allowed(regime):
            logger.warning("Trading not allowed in current market regime")
            return []

        # If no universe provided, use a default list (or implement scanner)
        if universe is None:
            logger.warning("No universe provided. Please provide a list of tickers to scan.")
            return []

        setups = []

        for ticker in universe:
            logger.info(f"Scanning {ticker}...")

            try:
                # Get stock info
                info = self.data_fetcher.get_stock_info(ticker)
                sector = info.get('sector', 'Unknown')

                # Layer 2: Check sector strength
                is_sector_strong, sector_details = self.sector_strength.is_sector_strong(sector)
                if not is_sector_strong:
                    logger.info(f"{ticker} - Sector {sector} not strong enough")
                    continue

                # Layer 3: Check stock selection criteria
                meets_criteria, stock_details = self.stock_selection.evaluate_stock(ticker)
                if not meets_criteria:
                    logger.info(f"{ticker} - Does not meet selection criteria")
                    continue

                # Check for entry trigger
                df = self.data_fetcher.get_stock_data(ticker, period="6mo")
                trigger_type, trigger_details = self.entry_detector.detect_trigger(ticker, df)

                if trigger_type == TriggerType.NONE:
                    logger.info(f"{ticker} - No entry trigger detected")
                    continue

                # Evaluate A+ criteria
                is_aplus, aplus_details = self.aplus_evaluator.evaluate_aplus_criteria(
                    ticker, sector, self.sector_strength, df
                )

                # Setup found!
                setup = {
                    'ticker': ticker,
                    'sector': sector,
                    'regime': regime.value,
                    'is_sector_strong': is_sector_strong,
                    'trigger_type': trigger_type.value,
                    'is_aplus': is_aplus,
                    'criteria_met': aplus_details.get('criteria_met', 0),
                    'date': datetime.now().strftime('%Y-%m-%d'),
                    'stock_details': stock_details,
                    'trigger_details': trigger_details,
                    'aplus_details': aplus_details
                }

                setups.append(setup)
                logger.info(f"✓ {ticker} - Valid setup found ({'A+' if is_aplus else 'Standard'})")

            except Exception as e:
                logger.error(f"Error scanning {ticker}: {e}")
                continue

        logger.info(f"Scan complete. Found {len(setups)} valid setups.")
        return setups

    def analyze_stock(self, ticker: str, date: str = None) -> Dict:
        """
        Comprehensive analysis of a single stock

        Args:
            ticker: Stock symbol
            date: Date to analyze (YYYY-MM-DD), defaults to latest

        Returns:
            Dictionary with complete analysis
        """
        logger.info(f"Analyzing {ticker}...")

        analysis = {
            'ticker': ticker,
            'date': date or datetime.now().strftime('%Y-%m-%d')
        }

        try:
            # Market regime
            regime, regime_details = self.market_regime.get_regime(date)
            analysis['market_regime'] = regime_details

            # Get stock info and data
            info = self.data_fetcher.get_stock_info(ticker)
            df = self.data_fetcher.get_stock_data(ticker, period="1y")

            if df.empty:
                analysis['error'] = 'No data available'
                return analysis

            sector = info.get('sector', 'Unknown')
            analysis['sector'] = sector

            # Sector strength
            is_sector_strong, sector_details = self.sector_strength.is_sector_strong(sector, date)
            analysis['sector_strength'] = sector_details
            analysis['is_sector_strong'] = is_sector_strong

            # Stock selection criteria
            meets_criteria, stock_details = self.stock_selection.evaluate_stock(ticker)
            analysis['stock_selection'] = stock_details
            analysis['meets_criteria'] = meets_criteria

            # Entry trigger
            trigger_type, trigger_details = self.entry_detector.detect_trigger(ticker, df)
            analysis['entry_trigger'] = trigger_details
            analysis['trigger_type'] = trigger_type.value

            # A+ criteria
            is_aplus, aplus_details = self.aplus_evaluator.evaluate_aplus_criteria(
                ticker, sector, self.sector_strength, df
            )
            analysis['aplus_evaluation'] = aplus_details
            analysis['is_aplus'] = is_aplus

            # Calculate position sizing (if valid setup)
            if meets_criteria:
                # Find swing low (simplified - use recent low)
                swing_low = df['Low'].tail(20).min()

                # Calculate ATR stop
                stop_price, stop_details = self.position_sizer.calculate_atr_stop(
                    ticker, swing_low, df
                )
                analysis['stop_loss'] = stop_details

                # Calculate position size
                current_price = df['Close'].iloc[-1]
                shares, position_details = self.position_sizer.calculate_position_size(
                    ticker, current_price, stop_price, is_aplus=is_aplus
                )
                analysis['position_sizing'] = position_details

                # Calculate profit targets
                targets = self.position_sizer.calculate_profit_targets(current_price, stop_price)
                analysis['profit_targets'] = targets

            # Trading decision
            can_trade = (
                self.market_regime.is_trading_allowed(regime) and
                is_sector_strong and
                meets_criteria and
                trigger_type != TriggerType.NONE
            )
            analysis['can_trade'] = can_trade

        except Exception as e:
            logger.error(f"Error analyzing {ticker}: {e}")
            analysis['error'] = str(e)

        return analysis

    def create_trade_plan(self, ticker: str) -> Dict:
        """
        Create detailed trade plan for a stock

        Args:
            ticker: Stock symbol

        Returns:
            Dictionary with trade plan details
        """
        analysis = self.analyze_stock(ticker)

        if not analysis.get('can_trade', False):
            return {
                'ticker': ticker,
                'can_trade': False,
                'reason': 'Does not meet all criteria'
            }

        # Extract key information
        position_details = analysis.get('position_sizing', {})
        stop_details = analysis.get('stop_loss', {})
        target_details = analysis.get('profit_targets', {})

        trade_plan = {
            'ticker': ticker,
            'sector': analysis.get('sector'),
            'date': datetime.now().strftime('%Y-%m-%d'),
            'setup_type': 'A+ Setup' if analysis.get('is_aplus') else 'Standard Setup',
            'trigger_type': analysis.get('trigger_type'),

            # Entry
            'entry_price': position_details.get('entry_price'),
            'shares': position_details.get('shares'),
            'position_value': position_details.get('position_value'),

            # Risk
            'stop_loss_price': stop_details.get('stop_price'),
            'risk_per_share': position_details.get('risk_per_share'),
            'risk_amount': position_details.get('risk_amount'),
            'risk_pct': position_details.get('risk_pct'),

            # Targets
            'target1_price': target_details.get('target1_price'),
            'target1_shares': position_details.get('shares', 0) // 2,
            'target2_method': '20-day EMA trail',

            # Market context
            'market_regime': analysis.get('market_regime', {}).get('regime'),
            'sector_strong': analysis.get('is_sector_strong'),

            # A+ criteria
            'is_aplus': analysis.get('is_aplus'),
            'criteria_met': analysis.get('aplus_evaluation', {}).get('criteria_met', 0),

            'can_trade': True
        }

        return trade_plan

    def check_portfolio_risk(self) -> Dict:
        """
        Check current portfolio risk and limits

        Returns:
            Dictionary with portfolio risk details
        """
        # Check drawdown
        drawdown_status, drawdown_details = self.position_sizer.check_drawdown_limits(
            self.peak_value
        )

        # Count positions by sector
        sector_counts = {}
        for pos in self.open_positions:
            sector = pos.get('sector', 'Unknown')
            sector_counts[sector] = sector_counts.get(sector, 0) + 1

        portfolio_risk = {
            'account_value': self.account_value,
            'peak_value': self.peak_value,
            'drawdown': drawdown_details,
            'total_positions': len(self.open_positions),
            'max_positions': self.config.get('account', {}).get('max_concurrent_positions', 10),
            'sector_counts': sector_counts,
            'max_sector_concentration': self.config.get('account', {}).get('max_sector_concentration', 3)
        }

        return portfolio_risk

    def get_market_overview(self) -> str:
        """
        Get formatted market overview

        Returns:
            Formatted string with market status
        """
        # Market regime
        regime_summary = self.market_regime.get_regime_summary()

        # Top sectors
        sectors_summary = self.sector_strength.get_all_sectors_summary()

        # Portfolio risk
        risk = self.check_portfolio_risk()

        overview = [
            regime_summary,
            sectors_summary,
            f"\n{'='*60}",
            f"PORTFOLIO STATUS",
            f"{'='*60}",
            f"Account Value: ${risk['account_value']:,.2f}",
            f"Peak Value: ${risk['peak_value']:,.2f}",
            f"Drawdown: {risk['drawdown']['drawdown_pct']:.2f}% ({risk['drawdown']['status']})",
            f"Open Positions: {risk['total_positions']}/{risk['max_positions']}",
            f"{'='*60}\n"
        ]

        return "\n".join(overview)

    def get_trade_plan_summary(self, trade_plan: Dict) -> str:
        """
        Get formatted trade plan summary

        Args:
            trade_plan: Trade plan dictionary

        Returns:
            Formatted string
        """
        if not trade_plan.get('can_trade', False):
            return f"\n{trade_plan['ticker']}: Cannot trade - {trade_plan.get('reason', 'Unknown')}\n"

        summary = [
            f"\n{'='*60}",
            f"TRADE PLAN: {trade_plan['ticker']}",
            f"{'='*60}",
            f"Setup Type: {trade_plan['setup_type']}",
            f"Sector: {trade_plan['sector']}",
            f"Trigger: {trade_plan['trigger_type']}",
            f"",
            f"ENTRY:",
            f"  Price: ${trade_plan['entry_price']:.2f}",
            f"  Shares: {trade_plan['shares']}",
            f"  Position Value: ${trade_plan['position_value']:,.2f}",
            f"",
            f"RISK MANAGEMENT:",
            f"  Stop Loss: ${trade_plan['stop_loss_price']:.2f}",
            f"  Risk/Share: ${trade_plan['risk_per_share']:.2f}",
            f"  Total Risk: ${trade_plan['risk_amount']:.2f} ({trade_plan['risk_pct']:.1f}%)",
            f"",
            f"PROFIT TARGETS:",
            f"  Target 1 (2R): ${trade_plan['target1_price']:.2f} - Sell {trade_plan['target1_shares']} shares (50%)",
            f"  Target 2: Trail remaining 50% with 20-day EMA",
            f"",
            f"CONTEXT:",
            f"  Market Regime: {trade_plan['market_regime']}",
            f"  Sector Strong: {'Yes' if trade_plan['sector_strong'] else 'No'}",
            f"  A+ Criteria Met: {trade_plan['criteria_met']}/7",
            f"{'='*60}\n"
        ]

        return "\n".join(summary)

    def update_account_value(self, new_value: float):
        """Update account value and peak if necessary"""
        self.account_value = new_value
        if new_value > self.peak_value:
            self.peak_value = new_value
        self.position_sizer.account_value = new_value
