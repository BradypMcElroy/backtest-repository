import streamlit as st
import pandas as pd
import requests
from datetime import datetime, timedelta
import pytz

st.set_page_config(page_title="TopStepX Dashboard", layout="wide")
st.title("📊 TopStepX Trading Dashboard")

BASE_URL = "https://api.topstepx.com/api"

# --- Authentication ---
@st.cache_data(ttl=3600)
def authenticate(api_key, username):
    """Login and get API token"""
    try:
        url = f"{BASE_URL}/Auth/loginKey"
        payload = {"userName": username, "apiKey": api_key}
        response = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=10)
        data = response.json()
        
        if data.get("success") and data.get("token"):
            return data["token"], None
        else:
            return None, data.get("errorMessage", "Authentication failed")
    except Exception as e:
        return None, str(e)

@st.cache_data(ttl=3600)
def get_accounts(token):
    """Get list of accounts"""
    try:
        url = f"{BASE_URL}/Account/search"
        payload = {"onlyActiveAccounts": True}
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        data = response.json()
        
        if data.get("success") and data.get("accounts"):
            accounts_dict = {}
            for account in data["accounts"]:
                accounts_dict[account["name"]] = account["id"]
            return accounts_dict, None
        else:
            return {}, data.get("errorMessage", "Could not fetch accounts")
    except Exception as e:
        return {}, str(e)

# --- Get Trades ---
@st.cache_data(ttl=300)
def get_trades(token, account_id, start_ts, end_ts):
    """Fetch trades from TopStepX API"""
    if not token or not account_id:
        return pd.DataFrame(), "Not authenticated or no account selected"
    
    try:
        url = f"{BASE_URL}/Trade/search"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "accept": "text/plain"
        }
        
        payload = {
            "accountId": int(account_id),
            "startTimestamp": start_ts,
            "endTimestamp": end_ts
        }
        
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            
            if data.get("success") and data.get("trades"):
                df = pd.DataFrame(data["trades"])
                if "creationTimestamp" in df.columns:
                    df["creationTimestamp"] = pd.to_datetime(df["creationTimestamp"])
                return df, None
            else:
                error_msg = data.get("errorMessage", "No trades found")
                return pd.DataFrame(), error_msg
        else:
            return pd.DataFrame(), f"HTTP {response.status_code}: {response.text}"
    
    except Exception as e:
        return pd.DataFrame(), str(e)

# --- Tab Selection ---
tab1, tab2 = st.tabs(["📡 Live Trading Data", "📁 Backtest Analysis"])

# ============================================
# TAB 1: LIVE TRADING DATA
# ============================================
with tab1:
    st.sidebar.header("Settings")
    
    # Initialize session state for saved credentials
    if 'saved_credentials' not in st.session_state:
        st.session_state.saved_credentials = {}
    
    # Credentials Management Section
    with st.sidebar.expander("🔑 Manage API Credentials", expanded=False):
        st.write("**Add New Account**")
        new_account_name = st.text_input("Account Nickname:", placeholder="e.g., Main Account", key="new_acct")
        new_api_key = st.text_input("API Key:", type="password", key="new_key")
        new_username = st.text_input("Username/Email:", placeholder="your.email@example.com", key="new_user")
        
        if st.button("💾 Save Account"):
            if new_account_name and new_api_key and new_username:
                st.session_state.saved_credentials[new_account_name] = {
                    'api_key': new_api_key,
                    'username': new_username
                }
                st.success(f"✅ Saved '{new_account_name}'")
            else:
                st.warning("Please fill in all fields")
        
        if st.session_state.saved_credentials:
            st.write("---")
            st.write("**Saved Accounts**")
            for acct_name in list(st.session_state.saved_credentials.keys()):
                col1, col2 = st.columns([3, 1])
                col1.write(f"🔹 {acct_name}")
                if col2.button("🗑️", key=f"del_{acct_name}"):
                    del st.session_state.saved_credentials[acct_name]
                    st.rerun()

    # Account Selection
    if st.session_state.saved_credentials:
        st.sidebar.write("---")
        selected_credential = st.sidebar.selectbox(
            "Select Account:",
            options=["Enter manually"] + list(st.session_state.saved_credentials.keys())
        )
        
        if selected_credential != "Enter manually":
            API_KEY = st.session_state.saved_credentials[selected_credential]['api_key']
            USERNAME = st.session_state.saved_credentials[selected_credential]['username']
            st.sidebar.success(f"✅ Using: {selected_credential}")
        else:
            API_KEY = st.sidebar.text_input("Enter your TopStepX API Key", type="password")
            USERNAME = st.sidebar.text_input("Enter your TopStepX Username/Email", placeholder="your.email@example.com")
    else:
        API_KEY = st.sidebar.text_input("Enter your TopStepX API Key", type="password")
        USERNAME = st.sidebar.text_input("Enter your TopStepX Username/Email", placeholder="your.email@example.com")

    # --- Date Range Selection ---
    st.sidebar.write("---")
    st.sidebar.subheader("Date Range")
    date_range = st.sidebar.radio("Select range:", [
        "Last Week", 
        "Last Month", 
        "Last Quarter", 
        "Last Year",
        "Custom"
    ])

    end_date = datetime.utcnow()

    if date_range == "Last Week":
        start_date = end_date - timedelta(days=7)
    elif date_range == "Last Month":
        start_date = end_date - timedelta(days=30)
    elif date_range == "Last Quarter":
        start_date = end_date - timedelta(days=90)
    elif date_range == "Last Year":
        start_date = end_date - timedelta(days=365)
    else:
        col1, col2 = st.sidebar.columns(2)
        with col1:
            start_date = st.date_input("Start Date:", value=end_date - timedelta(days=7))
        with col2:
            end_date = st.date_input("End Date:", value=end_date)
        start_date = datetime.combine(start_date, datetime.min.time())
        end_date = datetime.combine(end_date, datetime.max.time())

    # Convert to ISO format for API
    start_timestamp = start_date.isoformat() + "Z"
    end_timestamp = end_date.isoformat() + "Z"

    # --- Debug Section ---
    with st.sidebar.expander("🔧 Debug"):
        if st.button("Test Connection"):
            if not API_KEY or not USERNAME:
                st.warning("Enter API Key and Username")
            else:
                with st.spinner("Testing..."):
                    token, error = authenticate(API_KEY, USERNAME)
                    if error:
                        st.error(f"Auth Error: {error}")
                    else:
                        st.success("✅ Authentication successful!")
                        st.write(f"Token: {token[:20]}...")

    # --- Main Dashboard ---
    if not API_KEY or not USERNAME:
        st.info("👉 Enter your API Key and Username in the sidebar to get started")
    else:
        token, auth_error = authenticate(API_KEY, USERNAME)
        
        if auth_error:
            st.error(f"❌ Authentication failed: {auth_error}")
        else:
            accounts_dict, acct_error = get_accounts(token)
            
            if acct_error:
                st.error(f"❌ Could not fetch accounts: {acct_error}")
            elif not accounts_dict:
                st.warning("No active accounts found")
            else:
                selected_account_name = st.sidebar.selectbox("Select Account", list(accounts_dict.keys()))
                account_id = accounts_dict[selected_account_name]
                
                df, error = get_trades(token, account_id, start_timestamp, end_timestamp)
                
                if error:
                    st.error(f"❌ {error}")
                elif df.empty:
                    st.info(f"📭 No trades found for {selected_account_name} between {start_date.date()} and {end_date.date()}")
                else:
                    st.success(f"✅ Loaded {len(df)} trades from {selected_account_name}")
                    
                    # Convert timestamps to EST
                    if "creationTimestamp" in df.columns:
                        eastern = pytz.timezone('US/Eastern')
                        df["creationTimestamp"] = pd.to_datetime(df["creationTimestamp"]).dt.tz_convert(eastern)
                    
                    st.subheader("📈 Summary")
                    
                    total_pnl = df["profitAndLoss"].sum()
                    total_fees = df["fees"].sum()
                    net_pnl = total_pnl - total_fees
                    winning_trades = df[df["profitAndLoss"] > 0].shape[0]
                    losing_trades = df[df["profitAndLoss"] < 0].shape[0]
                    breakeven_trades = df[df["profitAndLoss"] == 0].shape[0] + df[df["profitAndLoss"].isna()].shape[0]
                    
                    col1, col2, col3, col4, col5 = st.columns(5)
                    col1.metric("Total Trades", len(df))
                    col2.metric("Gross P&L", f"${total_pnl:,.2f}")
                    col3.metric("Fees", f"${total_fees:,.2f}")
                    col4.metric("Net P&L", f"${net_pnl:,.2f}")
                    col5.metric("Win Rate", f"{(winning_trades/len(df)*100):.1f}%")
                    
                    st.subheader("📊 Trade Breakdown")
                    trade_col1, trade_col2, trade_col3 = st.columns(3)
                    trade_col1.metric("Winners", winning_trades)
                    trade_col2.metric("Losers", losing_trades)
                    trade_col3.metric("Breakeven/Open", breakeven_trades)
                    
                    st.subheader("📋 Trades Detail")
                    
                    display_df = df.copy()
                    
                    # Format timestamp for display (remove timezone info for cleaner display)
                    if "creationTimestamp" in display_df.columns:
                        display_df["creationTimestamp"] = display_df["creationTimestamp"].dt.strftime('%Y-%m-%d %H:%M:%S EST')
                    
                    display_df["side"] = display_df["side"].map({0: "Buy", 1: "Sell"})
                    display_df["profitAndLoss"] = display_df["profitAndLoss"].apply(lambda x: f"${x:,.2f}" if pd.notna(x) else "Open")
                    display_df["price"] = display_df["price"].apply(lambda x: f"${x:,.2f}")
                    display_df["fees"] = display_df["fees"].apply(lambda x: f"${x:,.2f}")
                    
                    st.dataframe(
                        display_df[["creationTimestamp", "contractId", "side", "size", "price", "profitAndLoss", "fees"]],
                        use_container_width=True,
                        hide_index=True
                    )
                    
                    st.subheader("📉 Performance Charts")
                    
                    chart_df = df.dropna(subset=["profitAndLoss"]).sort_values("creationTimestamp")
                    chart_df["cumulative_pnl"] = (chart_df["profitAndLoss"] - chart_df["fees"]).cumsum()
                    
                    if not chart_df.empty:
                        st.line_chart(chart_df.set_index("creationTimestamp")[["cumulative_pnl"]], use_container_width=True)
                    
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.write("**Trades by Contract**")
                        pnl_by_contract = df.dropna(subset=["profitAndLoss"]).groupby("contractId")["profitAndLoss"].sum().sort_values()
                        st.bar_chart(pnl_by_contract)
                    
                    with col2:
                        st.write("**Win/Loss Distribution**")
                        distribution = pd.DataFrame({
                            "Status": ["Winners", "Losers", "Breakeven/Open"],
                            "Count": [winning_trades, losing_trades, breakeven_trades]
                        })
                        st.bar_chart(distribution.set_index("Status"))
                    
                    st.subheader("💾 Export Data")
                    csv = df.to_csv(index=False)
                    st.download_button(
                        label="Download CSV",
                        data=csv,
                        file_name=f"topstepx_trades_{start_date.date()}_to_{end_date.date()}.csv",
                        mime="text/csv"
                    )

# ============================================
# TAB 2: BACKTEST ANALYSIS
# ============================================
with tab2:
    st.header("📁 Backtest Analysis")
    
    # Initialize session state
    if 'saved_backtests' not in st.session_state:
        st.session_state.saved_backtests = {}
    if 'saved_bots' not in st.session_state:
        st.session_state.saved_bots = {}
    if 'bot_results' not in st.session_state:
        st.session_state.bot_results = {}
    
    # Sub-tabs
    subtab1, subtab2 = st.tabs(["📊 Upload Backtest Results", "🤖 Run Bot on Historical Data"])
    
    # SUBTAB 1: Upload Backtest Results
    with subtab1:
        st.write("Upload pre-calculated backtest CSV files")
        
        col1, col2 = st.columns([2, 1])
        
        with col1:
            uploaded_file = st.file_uploader("Upload backtest CSV", type=['csv'], key="bt_csv")
        
        with col2:
            if uploaded_file:
                bt_name = st.text_input("Name:", value=uploaded_file.name.replace('.csv', ''), key="bt_n")
                if st.button("💾 Save"):
                    try:
                        bt_df = pd.read_csv(uploaded_file)
                        
                        # Convert date columns to EST if they look like timestamps
                        eastern = pytz.timezone('US/Eastern')
                        for col in bt_df.columns:
                            if 'date' in col.lower() or 'time' in col.lower():
                                try:
                                    # Check if it's Unix timestamp (numeric)
                                    if pd.api.types.is_numeric_dtype(bt_df[col]):
                                        # Check if timestamps are in milliseconds (typical if > 1e10)
                                        if bt_df[col].max() > 1e10:
                                            # Milliseconds - divide by 1000
                                            temp_series = pd.to_datetime(bt_df[col], unit='ms', utc=True)
                                        else:
                                            # Seconds
                                            temp_series = pd.to_datetime(bt_df[col], unit='s', utc=True)
                                        bt_df[col] = temp_series.dt.tz_convert(eastern)
                                    else:
                                        # Try to parse as datetime string
                                        temp_series = pd.to_datetime(bt_df[col], errors='coerce')
                                        if temp_series.notna().any():
                                            if temp_series.dt.tz is not None:
                                                bt_df[col] = temp_series.dt.tz_convert(eastern)
                                            else:
                                                # Assume UTC if no timezone
                                                bt_df[col] = temp_series.dt.tz_localize('UTC').dt.tz_convert(eastern)
                                except:
                                    pass  # Keep original if conversion fails
                        
                        st.session_state.saved_backtests[bt_name] = bt_df
                        st.success(f"✅ Saved '{bt_name}' (dates converted to EST)")
                    except Exception as e:
                        st.error(f"Error: {e}")
        
        if st.session_state.saved_backtests:
            st.write("---")
            st.subheader("📚 Saved Backtests")
            
            sel_bt = st.selectbox("Select:", list(st.session_state.saved_backtests.keys()))
            
            col1, col2 = st.columns([1, 4])
            if col1.button("🗑️ Delete"):
                del st.session_state.saved_backtests[sel_bt]
                st.rerun()
            
            if sel_bt:
                bt_df = st.session_state.saved_backtests[sel_bt]
                st.success(f"✅ {len(bt_df)} rows")
                
                with st.expander("Preview"):
                    st.dataframe(bt_df.head(10))
                    st.write(list(bt_df.columns))
                
                st.subheader("Map Columns")
                col1, col2 = st.columns(2)
                with col1:
                    date_col = st.selectbox("Date:", bt_df.columns, index=0)
                with col2:
                    pnl_col = st.selectbox("P&L:", bt_df.columns)
                
                if st.button("📊 Analyze"):
                    # Show formatted preview
                    preview_df = bt_df.copy()
                    
                    # Format P&L as dollars
                    if pnl_col in preview_df.columns:
                        preview_df[pnl_col] = preview_df[pnl_col].apply(lambda x: f"${x:,.2f}" if pd.notna(x) else "N/A")
                    
                    # Format date nicely
                    if date_col in preview_df.columns:
                        try:
                            preview_df[date_col] = pd.to_datetime(preview_df[date_col]).dt.strftime('%Y-%m-%d %H:%M:%S')
                        except:
                            pass
                    
                    st.subheader("Backtest Results")
                    st.dataframe(preview_df, use_container_width=True, hide_index=True)
                    
                    # Calculate summary stats
                    if pnl_col in bt_df.columns:
                        total_pnl = bt_df[pnl_col].sum()
                        winning_trades = len(bt_df[bt_df[pnl_col] > 0])
                        losing_trades = len(bt_df[bt_df[pnl_col] < 0])
                        win_rate = (winning_trades / len(bt_df) * 100) if len(bt_df) > 0 else 0
                        
                        st.subheader("Summary Statistics")
                        col1, col2, col3, col4 = st.columns(4)
                        col1.metric("Total Trades", len(bt_df))
                        col2.metric("Total P&L", f"${total_pnl:,.2f}")
                        col3.metric("Win Rate", f"{win_rate:.1f}%")
                        col4.metric("Winners/Losers", f"{winning_trades}/{losing_trades}")
        else:
            st.info("Upload CSV files to start")
    
    # SUBTAB 2: Bot Runner
    with subtab2:
        st.write("Upload bots and run on historical data")
        
        col1, col2 = st.columns([3, 1])
        with col1:
            bot_file = st.file_uploader("Upload Bot (.py)", type=['py'], key="bot_up")
        with col2:
            if bot_file:
                bot_n = st.text_input("Bot Name:", value=bot_file.name.replace('.py', ''), key="bot_nm")
                if st.button("💾 Save Bot"):
                    bot_code = bot_file.getvalue().decode("utf-8")
                    st.session_state.saved_bots[bot_n] = bot_code
                    st.success(f"✅ Saved: {bot_n}")
        
        if st.session_state.saved_bots:
            st.write("**Bots:**")
            for bn in list(st.session_state.saved_bots.keys()):
                col1, col2 = st.columns([3, 1])
                col1.write(f"🤖 {bn}")
                if col2.button("🗑️", key=f"del_{bn}"):
                    del st.session_state.saved_bots[bn]
                    st.rerun()
        
        hist_file = st.file_uploader("Upload Historical CSV", type=['csv'], key="hist_up")
        
        if hist_file:
            hist_df = pd.read_csv(hist_file)
            st.success(f"✅ {len(hist_df)} rows")
        
        if st.session_state.saved_bots and hist_file:
            st.write("---")
            sel_bot = st.selectbox("Select Bot:", list(st.session_state.saved_bots.keys()))
            
            col1, col2, col3 = st.columns(3)
            with col1:
                cap = st.number_input("Capital ($):", value=50000, step=1000)
            with col2:
                comm = st.number_input("Commission ($):", value=2.50, step=0.50)
            with col3:
                contract_type = st.selectbox("Contract:", ["MES", "MNQ", "GC", "Custom"])
            
            # Set contract multipliers
            multipliers = {
                "MES": 5,      # Micro E-mini S&P 500: $5 per point
                "MNQ": 2,      # Micro E-mini Nasdaq-100: $2 per point
                "GC": 100,     # Gold Futures: $100 per point
            }
            
            if contract_type == "Custom":
                multiplier = st.number_input("Custom Multiplier:", value=5.0, min_value=0.1, step=0.1)
            else:
                multiplier = multipliers[contract_type]
                st.info(f"💡 {contract_type} multiplier: ${multiplier} per point")
            
            if st.button("🚀 Run"):
                try:
                    exec_globals = {
                        'pd': pd,
                        'datetime': datetime,
                        'timedelta': timedelta,
                        'historical_data': hist_df,
                        'initial_capital': cap,
                        'commission': comm,
                        'contract_multiplier': multiplier,
                        'contract_name': contract_type,
                        'trades': []
                    }
                    exec(st.session_state.saved_bots[sel_bot], exec_globals)
                    
                    if exec_globals['trades']:
                        trades_df = pd.DataFrame(exec_globals['trades'])
                        
                        # Convert date column to EST
                        if 'date' in trades_df.columns:
                            try:
                                eastern = pytz.timezone('US/Eastern')
                                
                                # Check if it's Unix timestamp (numeric)
                                if pd.api.types.is_numeric_dtype(trades_df['date']):
                                    # Check if timestamps are in milliseconds
                                    if trades_df['date'].max() > 1e10:
                                        trades_df['date'] = pd.to_datetime(trades_df['date'], unit='ms', utc=True)
                                    else:
                                        trades_df['date'] = pd.to_datetime(trades_df['date'], unit='s', utc=True)
                                    trades_df['date'] = trades_df['date'].dt.tz_convert(eastern)
                                else:
                                    # String datetime
                                    trades_df['date'] = pd.to_datetime(trades_df['date'])
                                    if trades_df['date'].dt.tz is not None:
                                        trades_df['date'] = trades_df['date'].dt.tz_convert(eastern)
                                    else:
                                        trades_df['date'] = trades_df['date'].dt.tz_localize('UTC').dt.tz_convert(eastern)
                            except:
                                pass  # Keep original if conversion fails
                        
                        result_name = f"{sel_bot}_{contract_type}_{datetime.now().strftime('%H%M%S')}"
                        st.session_state.bot_results[result_name] = trades_df
                        st.success(f"✅ {len(trades_df)} trades generated (EST time)")
                        
                        # Quick stats
                        total_pnl = trades_df['pnl'].sum() if 'pnl' in trades_df.columns else 0
                        col1, col2, col3 = st.columns(3)
                        col1.metric("Total Trades", len(trades_df))
                        col2.metric("Total P&L", f"${total_pnl:,.2f}")
                        col3.metric("Contract", contract_type)
                        
                        # Format P&L for display
                        display_trades = trades_df.copy()
                        if 'pnl' in display_trades.columns:
                            display_trades['pnl'] = display_trades['pnl'].apply(lambda x: f"${x:,.2f}")
                        if 'entry_price' in display_trades.columns:
                            display_trades['entry_price'] = display_trades['entry_price'].apply(lambda x: f"${x:,.2f}")
                        if 'exit_price' in display_trades.columns:
                            display_trades['exit_price'] = display_trades['exit_price'].apply(lambda x: f"${x:,.2f}")
                        if 'date' in display_trades.columns:
                            display_trades['date'] = pd.to_datetime(display_trades['date']).dt.strftime('%Y-%m-%d %H:%M:%S')
                        
                        st.dataframe(display_trades.head(10), use_container_width=True, hide_index=True)
                    else:
                        st.error("No trades generated")
                except Exception as e:
                    st.error(f"Error: {e}")
                    st.code(str(e))
