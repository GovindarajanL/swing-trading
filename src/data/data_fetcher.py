"""
Data Fetcher Module
Handles fetching market data from yfinance and other sources
"""

import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import logging
from pathlib import Path
import pickle

logger = logging.getLogger(__name__)


class DataFetcher:
    """Fetches and caches market data for stocks and ETFs"""

    def __init__(self, cache_dir: str = "data/cache", cache_enabled: bool = True):
        self.cache_dir = Path(cache_dir)
        self.cache_enabled = cache_enabled
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def get_stock_data(self,
                       ticker: str,
                       start_date: Optional[str] = None,
                       end_date: Optional[str] = None,
                       period: str = "1y") -> pd.DataFrame:
        """
        Fetch OHLCV data for a ticker

        Args:
            ticker: Stock symbol
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
            period: Period if dates not specified (1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, 10y, ytd, max)

        Returns:
            DataFrame with OHLCV data
        """
        cache_key = f"{ticker}_{start_date}_{end_date}_{period}"

        # Check cache
        if self.cache_enabled:
            cached_data = self._get_from_cache(cache_key)
            if cached_data is not None:
                logger.debug(f"Using cached data for {ticker}")
                return cached_data

        try:
            logger.info(f"Fetching data for {ticker}")
            stock = yf.Ticker(ticker)

            if start_date and end_date:
                df = stock.history(start=start_date, end=end_date)
            else:
                df = stock.history(period=period)

            if df.empty:
                logger.warning(f"No data returned for {ticker}")
                return pd.DataFrame()

            # Store in cache
            if self.cache_enabled:
                self._save_to_cache(cache_key, df)

            return df

        except Exception as e:
            logger.error(f"Error fetching data for {ticker}: {e}")
            return pd.DataFrame()

    def get_multiple_stocks(self,
                           tickers: List[str],
                           start_date: Optional[str] = None,
                           end_date: Optional[str] = None,
                           period: str = "1y") -> Dict[str, pd.DataFrame]:
        """
        Fetch data for multiple tickers

        Args:
            tickers: List of stock symbols
            start_date: Start date
            end_date: End date
            period: Period if dates not specified

        Returns:
            Dictionary mapping ticker to DataFrame
        """
        data = {}
        for ticker in tickers:
            df = self.get_stock_data(ticker, start_date, end_date, period)
            if not df.empty:
                data[ticker] = df
        return data

    def get_stock_info(self, ticker: str) -> Dict:
        """
        Get stock information (market cap, sector, etc.)

        Args:
            ticker: Stock symbol

        Returns:
            Dictionary with stock info
        """
        try:
            stock = yf.Ticker(ticker)
            info = stock.info
            return info
        except Exception as e:
            logger.error(f"Error fetching info for {ticker}: {e}")
            return {}

    def get_earnings_dates(self, ticker: str) -> pd.DataFrame:
        """
        Get upcoming earnings dates

        Args:
            ticker: Stock symbol

        Returns:
            DataFrame with earnings dates
        """
        try:
            stock = yf.Ticker(ticker)
            earnings = stock.earnings_dates
            return earnings if earnings is not None else pd.DataFrame()
        except Exception as e:
            logger.error(f"Error fetching earnings dates for {ticker}: {e}")
            return pd.DataFrame()

    def get_current_price(self, ticker: str) -> Optional[float]:
        """
        Get current/latest price for a ticker

        Args:
            ticker: Stock symbol

        Returns:
            Current price or None
        """
        try:
            stock = yf.Ticker(ticker)
            data = stock.history(period="1d")
            if not data.empty:
                return float(data['Close'].iloc[-1])
            return None
        except Exception as e:
            logger.error(f"Error fetching current price for {ticker}: {e}")
            return None

    def calculate_atr(self, df: pd.DataFrame, period: int = 14) -> pd.Series:
        """
        Calculate Average True Range (ATR)

        Args:
            df: DataFrame with OHLC data
            period: ATR period (default 14)

        Returns:
            Series with ATR values
        """
        high = df['High']
        low = df['Low']
        close = df['Close']

        # True Range
        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())

        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=period).mean()

        return atr

    def calculate_rsi(self, df: pd.DataFrame, period: int = 14) -> pd.Series:
        """
        Calculate Relative Strength Index (RSI)

        Args:
            df: DataFrame with Close prices
            period: RSI period (default 14)

        Returns:
            Series with RSI values
        """
        close = df['Close']
        delta = close.diff()

        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()

        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))

        return rsi

    def calculate_sma(self, df: pd.DataFrame, period: int) -> pd.Series:
        """
        Calculate Simple Moving Average

        Args:
            df: DataFrame with Close prices
            period: SMA period

        Returns:
            Series with SMA values
        """
        return df['Close'].rolling(window=period).mean()

    def calculate_ema(self, df: pd.DataFrame, period: int) -> pd.Series:
        """
        Calculate Exponential Moving Average

        Args:
            df: DataFrame with Close prices
            period: EMA period

        Returns:
            Series with EMA values
        """
        return df['Close'].ewm(span=period, adjust=False).mean()

    def calculate_volume_avg(self, df: pd.DataFrame, period: int = 20) -> pd.Series:
        """
        Calculate average volume

        Args:
            df: DataFrame with Volume data
            period: Period for average

        Returns:
            Series with average volume
        """
        return df['Volume'].rolling(window=period).mean()

    def get_52_week_high(self, df: pd.DataFrame) -> float:
        """Get 52-week high price"""
        return df['High'].rolling(window=252).max().iloc[-1]

    def _get_from_cache(self, key: str) -> Optional[pd.DataFrame]:
        """Retrieve data from cache"""
        cache_file = self.cache_dir / f"{key}.pkl"
        if cache_file.exists():
            try:
                with open(cache_file, 'rb') as f:
                    return pickle.load(f)
            except Exception as e:
                logger.warning(f"Error reading cache: {e}")
        return None

    def _save_to_cache(self, key: str, data: pd.DataFrame):
        """Save data to cache"""
        cache_file = self.cache_dir / f"{key}.pkl"
        try:
            with open(cache_file, 'wb') as f:
                pickle.dump(data, f)
        except Exception as e:
            logger.warning(f"Error saving to cache: {e}")

    def clear_cache(self):
        """Clear all cached data"""
        if self.cache_dir.exists():
            for cache_file in self.cache_dir.glob("*.pkl"):
                cache_file.unlink()
            logger.info("Cache cleared")
