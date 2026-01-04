"""
Trade Tracker
Logs and manages trade records
"""

import pandas as pd
import sqlite3
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class TradeTracker:
    """
    Tracks trades and maintains trade log
    """

    def __init__(self, db_path: str = "logs/performance.db", csv_path: str = "logs/trade_log.csv"):
        """
        Initialize trade tracker

        Args:
            db_path: Path to SQLite database
            csv_path: Path to CSV trade log
        """
        self.db_path = Path(db_path)
        self.csv_path = Path(csv_path)

        # Create directories if needed
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.csv_path.parent.mkdir(parents=True, exist_ok=True)

        # Initialize database
        self._init_database()

    def _init_database(self):
        """Initialize SQLite database with trade tables"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Trades table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS trades (
                trade_id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT NOT NULL,
                sector TEXT,
                entry_date TEXT,
                exit_date TEXT,
                entry_price REAL,
                stop_loss_price REAL,
                target1_price REAL,
                shares INTEGER,
                position_value REAL,
                risk_pct REAL,
                risk_amount REAL,
                is_aplus INTEGER,
                criteria_met INTEGER,
                market_regime TEXT,
                trigger_type TEXT,
                exit_price REAL,
                exit_reason TEXT,
                profit_loss REAL,
                r_multiple REAL,
                holding_period_days INTEGER,
                notes TEXT,
                status TEXT DEFAULT 'open',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Partial exits table (for tracking Target 1, Target 2 exits)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS partial_exits (
                exit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                trade_id INTEGER,
                exit_date TEXT,
                shares_sold INTEGER,
                exit_price REAL,
                exit_type TEXT,
                profit_loss REAL,
                notes TEXT,
                FOREIGN KEY (trade_id) REFERENCES trades (trade_id)
            )
        ''')

        # Performance snapshots
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS performance_snapshots (
                snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT,
                account_value REAL,
                peak_value REAL,
                drawdown_pct REAL,
                total_trades INTEGER,
                open_positions INTEGER,
                win_rate REAL,
                avg_win_r REAL,
                avg_loss_r REAL,
                profit_factor REAL,
                total_r REAL
            )
        ''')

        conn.commit()
        conn.close()

        logger.info("Trade tracking database initialized")

    def log_trade_entry(self, trade_plan: Dict) -> int:
        """
        Log a new trade entry

        Args:
            trade_plan: Trade plan dictionary from trading system

        Returns:
            trade_id
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('''
            INSERT INTO trades (
                ticker, sector, entry_date, entry_price, stop_loss_price,
                target1_price, shares, position_value, risk_pct, risk_amount,
                is_aplus, criteria_met, market_regime, trigger_type, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            trade_plan.get('ticker'),
            trade_plan.get('sector'),
            trade_plan.get('date') or datetime.now().strftime('%Y-%m-%d'),
            trade_plan.get('entry_price'),
            trade_plan.get('stop_loss_price'),
            trade_plan.get('target1_price'),
            trade_plan.get('shares'),
            trade_plan.get('position_value'),
            trade_plan.get('risk_pct'),
            trade_plan.get('risk_amount'),
            1 if trade_plan.get('is_aplus') else 0,
            trade_plan.get('criteria_met', 0),
            trade_plan.get('market_regime'),
            trade_plan.get('trigger_type'),
            'open'
        ))

        trade_id = cursor.lastrowid
        conn.commit()
        conn.close()

        logger.info(f"Trade entry logged: {trade_plan.get('ticker')} (ID: {trade_id})")

        # Also append to CSV
        self._append_to_csv(trade_plan, trade_id)

        return trade_id

    def log_partial_exit(self, trade_id: int, shares_sold: int, exit_price: float,
                        exit_type: str, date: str = None, notes: str = None):
        """
        Log a partial exit (Target 1 or Target 2)

        Args:
            trade_id: Trade ID
            shares_sold: Number of shares sold
            exit_price: Exit price
            exit_type: 'target1', 'target2', 'stop_loss', 'time_stop', 'manual'
            date: Exit date (YYYY-MM-DD), defaults to today
            notes: Optional notes
        """
        if date is None:
            date = datetime.now().strftime('%Y-%m-%d')

        # Get trade details
        trade = self.get_trade(trade_id)
        if not trade:
            logger.error(f"Trade ID {trade_id} not found")
            return

        entry_price = trade['entry_price']
        profit_loss = (exit_price - entry_price) * shares_sold

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('''
            INSERT INTO partial_exits (
                trade_id, exit_date, shares_sold, exit_price, exit_type, profit_loss, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (trade_id, date, shares_sold, exit_price, exit_type, profit_loss, notes))

        conn.commit()
        conn.close()

        logger.info(
            f"Partial exit logged: Trade {trade_id}, {shares_sold} shares @ ${exit_price:.2f} "
            f"({exit_type}), P/L: ${profit_loss:.2f}"
        )

    def close_trade(self, trade_id: int, exit_date: str = None, exit_price: float = None,
                   exit_reason: str = None, notes: str = None):
        """
        Close a trade completely

        Args:
            trade_id: Trade ID
            exit_date: Exit date (YYYY-MM-DD), defaults to today
            exit_price: Exit price (required)
            exit_reason: Reason for exit
            notes: Optional notes
        """
        if exit_date is None:
            exit_date = datetime.now().strftime('%Y-%m-%d')

        # Get trade details
        trade = self.get_trade(trade_id)
        if not trade:
            logger.error(f"Trade ID {trade_id} not found")
            return

        entry_date = datetime.strptime(trade['entry_date'], '%Y-%m-%d')
        exit_date_dt = datetime.strptime(exit_date, '%Y-%m-%d')
        holding_period = (exit_date_dt - entry_date).days

        # Calculate P/L
        entry_price = trade['entry_price']
        shares = trade['shares']

        # Get partial exits to calculate remaining shares
        partial_exits = self.get_partial_exits(trade_id)
        shares_already_sold = sum(pe['shares_sold'] for pe in partial_exits)
        remaining_shares = shares - shares_already_sold

        # Calculate total P/L
        partial_pl = sum(pe['profit_loss'] for pe in partial_exits)
        remaining_pl = (exit_price - entry_price) * remaining_shares if remaining_shares > 0 else 0
        total_pl = partial_pl + remaining_pl

        # Calculate R-multiple
        risk_amount = trade['risk_amount']
        r_multiple = total_pl / risk_amount if risk_amount > 0 else 0

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('''
            UPDATE trades
            SET exit_date = ?, exit_price = ?, exit_reason = ?,
                profit_loss = ?, r_multiple = ?, holding_period_days = ?,
                notes = ?, status = 'closed'
            WHERE trade_id = ?
        ''', (exit_date, exit_price, exit_reason, total_pl, r_multiple,
              holding_period, notes, trade_id))

        conn.commit()
        conn.close()

        logger.info(
            f"Trade closed: {trade['ticker']} (ID: {trade_id}), "
            f"P/L: ${total_pl:.2f} ({r_multiple:.2f}R), "
            f"Holding period: {holding_period} days"
        )

    def get_trade(self, trade_id: int) -> Optional[Dict]:
        """Get trade details by ID"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('SELECT * FROM trades WHERE trade_id = ?', (trade_id,))
        row = cursor.fetchone()
        conn.close()

        if row:
            columns = [desc[0] for desc in cursor.description]
            return dict(zip(columns, row))
        return None

    def get_partial_exits(self, trade_id: int) -> List[Dict]:
        """Get all partial exits for a trade"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('SELECT * FROM partial_exits WHERE trade_id = ?', (trade_id,))
        rows = cursor.fetchall()

        columns = [desc[0] for desc in cursor.description]
        exits = [dict(zip(columns, row)) for row in rows]

        conn.close()
        return exits

    def get_open_trades(self) -> List[Dict]:
        """Get all open trades"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('SELECT * FROM trades WHERE status = "open"')
        rows = cursor.fetchall()

        columns = [desc[0] for desc in cursor.description]
        trades = [dict(zip(columns, row)) for row in rows]

        conn.close()
        return trades

    def get_closed_trades(self, limit: int = None) -> List[Dict]:
        """Get closed trades"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        query = 'SELECT * FROM trades WHERE status = "closed" ORDER BY exit_date DESC'
        if limit:
            query += f' LIMIT {limit}'

        cursor.execute(query)
        rows = cursor.fetchall()

        columns = [desc[0] for desc in cursor.description]
        trades = [dict(zip(columns, row)) for row in rows]

        conn.close()
        return trades

    def get_all_trades(self) -> pd.DataFrame:
        """Get all trades as DataFrame"""
        conn = sqlite3.connect(self.db_path)
        df = pd.read_sql_query('SELECT * FROM trades', conn)
        conn.close()
        return df

    def _append_to_csv(self, trade_plan: Dict, trade_id: int):
        """Append trade to CSV log"""
        try:
            # Check if CSV exists
            if self.csv_path.exists():
                df = pd.read_csv(self.csv_path)
            else:
                df = pd.DataFrame()

            # Create new row
            new_row = {
                'trade_id': trade_id,
                'ticker': trade_plan.get('ticker'),
                'sector': trade_plan.get('sector'),
                'entry_date': trade_plan.get('date'),
                'entry_price': trade_plan.get('entry_price'),
                'stop_loss': trade_plan.get('stop_loss_price'),
                'target1': trade_plan.get('target1_price'),
                'shares': trade_plan.get('shares'),
                'risk_pct': trade_plan.get('risk_pct'),
                'is_aplus': trade_plan.get('is_aplus'),
                'status': 'open'
            }

            df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
            df.to_csv(self.csv_path, index=False)

        except Exception as e:
            logger.warning(f"Error appending to CSV: {e}")

    def log_performance_snapshot(self, account_value: float, peak_value: float,
                                 open_positions_count: int):
        """Log daily performance snapshot"""
        drawdown_pct = ((peak_value - account_value) / peak_value) * 100 if peak_value > 0 else 0

        # Calculate metrics
        closed_trades = self.get_closed_trades()
        total_trades = len(closed_trades)

        if total_trades > 0:
            wins = [t for t in closed_trades if t['r_multiple'] > 0]
            losses = [t for t in closed_trades if t['r_multiple'] <= 0]

            win_rate = len(wins) / total_trades * 100
            avg_win_r = sum(t['r_multiple'] for t in wins) / len(wins) if wins else 0
            avg_loss_r = sum(t['r_multiple'] for t in losses) / len(losses) if losses else 0

            total_win = sum(t['profit_loss'] for t in wins)
            total_loss = abs(sum(t['profit_loss'] for t in losses))
            profit_factor = total_win / total_loss if total_loss > 0 else 0

            total_r = sum(t['r_multiple'] for t in closed_trades)
        else:
            win_rate = 0
            avg_win_r = 0
            avg_loss_r = 0
            profit_factor = 0
            total_r = 0

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('''
            INSERT INTO performance_snapshots (
                date, account_value, peak_value, drawdown_pct, total_trades,
                open_positions, win_rate, avg_win_r, avg_loss_r, profit_factor, total_r
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            datetime.now().strftime('%Y-%m-%d'),
            account_value, peak_value, drawdown_pct, total_trades,
            open_positions_count, win_rate, avg_win_r, avg_loss_r,
            profit_factor, total_r
        ))

        conn.commit()
        conn.close()
