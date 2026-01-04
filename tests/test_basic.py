"""
Basic tests for swing trading system
"""

import pytest
import pandas as pd
from pathlib import Path
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.trading_system import TradingSystem
from src.data.data_fetcher import DataFetcher
from src.filters.market_regime import MarketRegimeFilter, RegimeState


class TestDataFetcher:
    """Test data fetching functionality"""

    def test_init(self):
        """Test DataFetcher initialization"""
        fetcher = DataFetcher()
        assert fetcher is not None

    def test_get_stock_data(self):
        """Test fetching stock data"""
        fetcher = DataFetcher(cache_enabled=False)
        df = fetcher.get_stock_data('SPY', period='1mo')
        assert not df.empty
        assert 'Close' in df.columns

    def test_calculate_sma(self):
        """Test SMA calculation"""
        fetcher = DataFetcher(cache_enabled=False)
        df = fetcher.get_stock_data('SPY', period='3mo')
        sma = fetcher.calculate_sma(df, 50)
        assert len(sma) == len(df)


class TestMarketRegime:
    """Test market regime filter"""

    def test_init(self):
        """Test MarketRegimeFilter initialization"""
        fetcher = DataFetcher(cache_enabled=False)
        config = {
            'market_regime': {
                'indices': ['SPY', 'QQQ'],
                'ma_period': 50
            }
        }
        regime_filter = MarketRegimeFilter(fetcher, config)
        assert regime_filter is not None

    def test_get_regime(self):
        """Test regime determination"""
        fetcher = DataFetcher(cache_enabled=False)
        config = {
            'market_regime': {
                'indices': ['SPY', 'QQQ'],
                'ma_period': 50
            },
            'risk': {
                'regime_risk': {
                    'bullish': 1.0,
                    'mixed': 0.5,
                    'bearish': 0.5
                }
            }
        }
        regime_filter = MarketRegimeFilter(fetcher, config)
        regime, details = regime_filter.get_regime()

        assert regime in [RegimeState.BULLISH, RegimeState.MIXED, RegimeState.BEARISH]
        assert 'SPY' in details
        assert 'QQQ' in details


class TestTradingSystem:
    """Test main trading system"""

    def test_init(self):
        """Test TradingSystem initialization"""
        system = TradingSystem(account_value=100000)
        assert system.account_value == 100000

    def test_market_overview(self):
        """Test market overview generation"""
        system = TradingSystem(account_value=100000)
        overview = system.get_market_overview()
        assert isinstance(overview, str)
        assert 'MARKET REGIME' in overview


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
