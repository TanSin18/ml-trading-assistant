"""
Streamlit dashboard for trading system visualization.
Interactive interface for monitoring trades, performance, and market analysis.

Run with: streamlit run trading_system/dashboard.py
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, date, timedelta
import sys
from pathlib import Path

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from trading_system.trade_logger import TradeLogger
from trading_system.data_collector import DataCollector
from trading_system.ml_model import MLModel
from trading_system.config import config


# Page config
st.set_page_config(
    page_title="ML Trading Assistant",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)


@st.cache_data(ttl=300)  # Cache for 5 minutes
def load_trade_data(days=30):
    """Load trade history"""
    logger = TradeLogger()
    return logger.get_trade_history(days)


@st.cache_data(ttl=300)
def load_performance_metrics(days=30):
    """Load performance metrics"""
    logger = TradeLogger()
    return logger.get_performance_metrics(days)


@st.cache_data(ttl=60)  # Cache for 1 minute
def load_open_positions():
    """Load open positions"""
    logger = TradeLogger()
    return logger.get_open_positions()


@st.cache_data(ttl=300)
def load_market_data():
    """Load current market data"""
    collector = DataCollector()
    return collector.get_market_snapshot('SPY')


def main():
    """Main dashboard function"""

    # Header
    st.title("📈 ML Trading Assistant Dashboard")
    st.markdown(f"*Updated: {datetime.now().strftime('%B %d, %Y at %I:%M %p')}*")

    # Sidebar
    st.sidebar.title("Navigation")
    page = st.sidebar.radio(
        "Select Page",
        ["Overview", "Open Positions", "Trade History", "Performance Analytics", "Market Data", "Settings"]
    )

    # Main content
    if page == "Overview":
        show_overview()
    elif page == "Open Positions":
        show_open_positions()
    elif page == "Trade History":
        show_trade_history()
    elif page == "Performance Analytics":
        show_performance_analytics()
    elif page == "Market Data":
        show_market_data()
    elif page == "Settings":
        show_settings()


def show_overview():
    """Dashboard overview page"""

    st.header("📊 Trading Overview")

    # Load data
    positions = load_open_positions()
    metrics_7d = load_performance_metrics(7)
    metrics_30d = load_performance_metrics(30)

    # Key metrics row
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            "Weekly P&L",
            f"${metrics_7d['total_pnl']:+,.2f}",
            delta=f"{metrics_7d['win_rate']:.1f}% Win Rate"
        )

    with col2:
        st.metric(
            "Open Positions",
            len(positions),
            delta=f"Max: {config.trading.max_positions}"
        )

    with col3:
        total_unrealized = sum(p.get('current_pnl', 0) for p in positions) if positions else 0
        st.metric(
            "Unrealized P&L",
            f"${total_unrealized:+,.2f}"
        )

    with col4:
        st.metric(
            "30-Day Sharpe",
            f"{metrics_30d['sharpe_ratio']:.2f}"
        )

    # Two columns for charts
    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("📈 P&L Trend (30 Days)")
        show_pnl_chart(30)

    with col_right:
        st.subheader("🎯 Strategy Performance")
        show_strategy_breakdown()

    # Recent trades
    st.subheader("🕐 Recent Activity")
    df = load_trade_data(7)

    if not df.empty:
        # Show last 5 trades
        recent = df.head(5)[['entry_date', 'ticker', 'strategy', 'strike', 'outcome', 'profit_loss']]
        recent['profit_loss'] = recent['profit_loss'].apply(lambda x: f"${x:+,.2f}" if pd.notna(x) else "OPEN")

        st.dataframe(recent, use_container_width=True, hide_index=True)
    else:
        st.info("No recent trades")


def show_open_positions():
    """Open positions page"""

    st.header("💼 Open Positions")

    positions = load_open_positions()

    if not positions:
        st.info("No open positions")
        return

    # Summary metrics
    total_capital_used = sum(p['strike'] * 100 * p['contracts'] for p in positions)
    total_unrealized = sum(p.get('current_pnl', 0) for p in positions)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Total Positions", len(positions))
    with col2:
        st.metric("Capital Deployed", f"${total_capital_used:,.0f}")
    with col3:
        st.metric("Total Unrealized P&L", f"${total_unrealized:+,.2f}")

    # Position details
    st.subheader("Position Details")

    for pos in positions:
        with st.expander(
            f"{pos['ticker']} ${pos['strike']:.0f} {pos['option_type']} - "
            f"Exp: {pos['expiration']} - P&L: ${pos.get('current_pnl', 0):+.2f}"
        ):
            col1, col2 = st.columns(2)

            with col1:
                st.write("**Entry Details**")
                st.write(f"Entry Date: {pos['entry_date']}")
                st.write(f"Strategy: {pos['strategy']}")
                st.write(f"Contracts: {pos['contracts']}")
                st.write(f"Premium Collected: ${pos['premium']:.2f}")
                st.write(f"Underlying Entry: ${pos['underlying_price_entry']:.2f}")

            with col2:
                st.write("**Current Status**")
                st.write(f"Days Held: {pos['days_held']}")
                st.write(f"Days to Expiration: {pos['days_to_expiration']}")
                st.write(f"Current P&L: ${pos.get('current_pnl', 0):+.2f}")
                st.write(f"P&L %: {pos.get('unrealized_pnl_pct', 0):+.1f}%")
                st.write(f"Regime: {pos.get('regime_entry', 'N/A')}")


def show_trade_history():
    """Trade history page"""

    st.header("📜 Trade History")

    # Date filter
    col1, col2 = st.columns(2)
    with col1:
        days_back = st.selectbox("Time Period", [7, 30, 90, 180, 365], index=1)

    df = load_trade_data(days_back)

    if df.empty:
        st.info("No trade history")
        return

    # Filter options
    with col2:
        filter_outcome = st.multiselect(
            "Filter by Outcome",
            ['WIN', 'LOSS', 'BREAK_EVEN'],
            default=['WIN', 'LOSS', 'BREAK_EVEN']
        )

    # Filter dataframe
    if filter_outcome:
        df_filtered = df[df['outcome'].isin(filter_outcome)]
    else:
        df_filtered = df

    # Summary stats
    if not df_filtered.empty and df_filtered['exit_date'].notna().any():
        closed_trades = df_filtered[df_filtered['exit_date'].notna()]

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Trades", len(closed_trades))
        with col2:
            wins = len(closed_trades[closed_trades['outcome'] == 'WIN'])
            win_rate = wins / len(closed_trades) * 100 if len(closed_trades) > 0 else 0
            st.metric("Win Rate", f"{win_rate:.1f}%")
        with col3:
            total_pnl = closed_trades['profit_loss'].sum()
            st.metric("Total P&L", f"${total_pnl:+,.2f}")
        with col4:
            avg_pnl = closed_trades['profit_loss'].mean()
            st.metric("Avg P&L", f"${avg_pnl:+,.2f}")

    # Trade table
    st.subheader("Trade Log")
    display_df = df_filtered.copy()

    # Format columns
    if 'profit_loss' in display_df.columns:
        display_df['profit_loss'] = display_df['profit_loss'].apply(
            lambda x: f"${x:+,.2f}" if pd.notna(x) else "OPEN"
        )

    st.dataframe(display_df, use_container_width=True, hide_index=True)

    # Download button
    csv = df_filtered.to_csv(index=False)
    st.download_button(
        "📥 Download CSV",
        csv,
        "trade_history.csv",
        "text/csv"
    )


def show_performance_analytics():
    """Performance analytics page"""

    st.header("📊 Performance Analytics")

    # Time period selector
    period = st.selectbox("Analysis Period", [7, 30, 90, 180], index=1)

    metrics = load_performance_metrics(period)

    if metrics['total_trades'] == 0:
        st.info("No closed trades in this period")
        return

    # Key metrics
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Win Rate", f"{metrics['win_rate']:.1f}%")
    with col2:
        st.metric("Total P&L", f"${metrics['total_pnl']:+,.2f}")
    with col3:
        st.metric("Sharpe Ratio", f"{metrics['sharpe_ratio']:.2f}")
    with col4:
        st.metric("Profit Factor", f"{metrics['profit_factor']:.2f}")

    # Charts
    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("Win/Loss Distribution")
        fig = go.Figure(data=[
            go.Bar(
                x=['Wins', 'Losses'],
                y=[metrics['wins'], metrics['losses']],
                marker_color=['green', 'red']
            )
        ])
        fig.update_layout(height=300)
        st.plotly_chart(fig, use_container_width=True)

    with col_right:
        st.subheader("Avg Win vs Avg Loss")
        fig = go.Figure(data=[
            go.Bar(
                x=['Avg Win', 'Avg Loss'],
                y=[metrics['avg_win'], abs(metrics['avg_loss'])],
                marker_color=['green', 'red']
            )
        ])
        fig.update_layout(height=300)
        st.plotly_chart(fig, use_container_width=True)

    # Trade outcomes by strategy
    st.subheader("Performance by Strategy")
    df = load_trade_data(period)

    if not df.empty and df['exit_date'].notna().any():
        closed = df[df['exit_date'].notna()]
        strategy_stats = closed.groupby('strategy').agg({
            'profit_loss': ['count', 'sum', 'mean'],
            'outcome': lambda x: (x == 'WIN').sum() / len(x) * 100
        }).round(2)

        st.dataframe(strategy_stats, use_container_width=True)


def show_pnl_chart(days=30):
    """Show P&L chart"""

    df = load_trade_data(days)

    if df.empty or df['exit_date'].isna().all():
        st.info("No closed trades to chart")
        return

    # Get closed trades
    closed = df[df['exit_date'].notna()].copy()
    closed['exit_date'] = pd.to_datetime(closed['exit_date'])
    closed = closed.sort_values('exit_date')

    # Cumulative P&L
    closed['cumulative_pnl'] = closed['profit_loss'].cumsum()

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=closed['exit_date'],
        y=closed['cumulative_pnl'],
        mode='lines+markers',
        name='Cumulative P&L',
        line=dict(color='blue', width=2),
        fill='tozeroy'
    ))

    fig.update_layout(
        height=300,
        xaxis_title="Date",
        yaxis_title="Cumulative P&L ($)",
        hovermode='x unified'
    )

    st.plotly_chart(fig, use_container_width=True)


def show_strategy_breakdown():
    """Show strategy performance breakdown"""

    df = load_trade_data(30)

    if df.empty or df['exit_date'].isna().all():
        st.info("No closed trades")
        return

    closed = df[df['exit_date'].notna()]

    # Count by strategy and outcome
    strategy_counts = closed.groupby(['strategy', 'outcome']).size().unstack(fill_value=0)

    fig = go.Figure()

    if 'WIN' in strategy_counts.columns:
        fig.add_trace(go.Bar(
            name='Wins',
            x=strategy_counts.index,
            y=strategy_counts['WIN'],
            marker_color='green'
        ))

    if 'LOSS' in strategy_counts.columns:
        fig.add_trace(go.Bar(
            name='Losses',
            x=strategy_counts.index,
            y=strategy_counts['LOSS'],
            marker_color='red'
        ))

    fig.update_layout(
        barmode='stack',
        height=300,
        xaxis_title="Strategy",
        yaxis_title="Number of Trades"
    )

    st.plotly_chart(fig, use_container_width=True)


def show_market_data():
    """Market data page"""

    st.header("📈 Market Data")

    # Load market data
    with st.spinner("Loading market data..."):
        spy_snapshot = load_market_data()

    if not spy_snapshot:
        st.error("Failed to load market data")
        return

    # Current price
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            "SPY Price",
            f"${spy_snapshot['price']:.2f}",
            delta=f"{spy_snapshot['price_change']:+.2f}%"
        )

    indicators = spy_snapshot.get('indicators', {})

    with col2:
        st.metric("RSI (14)", f"{indicators.get('rsi_14', 0):.1f}")

    with col3:
        st.metric("Volatility (20d)", f"{indicators.get('volatility_20', 0):.1f}%")

    with col4:
        st.metric("Volume Ratio", f"{indicators.get('volume_ratio', 0):.2f}x")

    # Price chart
    st.subheader("Price History (60 Days)")

    price_data = spy_snapshot.get('price_data')

    if price_data is not None and not price_data.empty:
        fig = go.Figure()

        fig.add_trace(go.Candlestick(
            x=price_data.index,
            open=price_data['open'],
            high=price_data['high'],
            low=price_data['low'],
            close=price_data['close'],
            name='SPY'
        ))

        # Add moving averages
        if 'ma_20' in indicators and 'ma_50' in indicators:
            fig.add_hline(y=indicators['ma_20'], line_dash="dash", line_color="blue",
                         annotation_text="20 MA")
            fig.add_hline(y=indicators['ma_50'], line_dash="dash", line_color="red",
                         annotation_text="50 MA")

        fig.update_layout(height=400, xaxis_rangeslider_visible=False)
        st.plotly_chart(fig, use_container_width=True)


def show_settings():
    """Settings page"""

    st.header("⚙️ Settings")

    st.subheader("Trading Configuration")

    col1, col2 = st.columns(2)

    with col1:
        st.write("**Capital Settings**")
        st.write(f"Total Capital: ${config.trading.total_capital:,.0f}")
        st.write(f"Max Risk/Trade: ${config.trading.max_risk_per_trade:,.0f}")
        st.write(f"Max Positions: {config.trading.max_positions}")

    with col2:
        st.write("**Strategy Settings**")
        st.write(f"Preferred Tickers: {', '.join(config.trading.preferred_tickers)}")
        st.write(f"DTE Range: {config.trading.preferred_dte_min}-{config.trading.preferred_dte_max} days")
        st.write(f"Put Delta Range: {config.strategy.csp_delta_min}-{config.strategy.csp_delta_max}")

    st.subheader("API Status")

    col1, col2 = st.columns(2)

    with col1:
        st.write("**Anthropic API**")
        if config.api.anthropic_api_key:
            st.success("✅ Configured")
        else:
            st.error("❌ Not configured")

    with col2:
        st.write("**Telegram**")
        if config.api.telegram_bot_token and config.api.telegram_chat_id:
            st.success("✅ Configured")
        else:
            st.warning("⚠️ Not configured")

    st.subheader("ML Model Status")

    ml_model = MLModel()
    stats = ml_model.get_model_stats()

    if stats['status'] == 'trained':
        st.success(f"✅ Model trained with {stats['features']} features")
        if 'metrics' in stats and stats['metrics']:
            st.write(f"Accuracy: {stats['metrics'].get('accuracy', 0):.1%}")
    else:
        st.warning("⚠️ Model not trained yet")

    # System info
    st.subheader("System Information")
    st.write(f"Database: {config.database_path}")
    st.write(f"Models: {config.models_path}")


if __name__ == "__main__":
    main()
