import streamlit as st
import sqlite3
import hashlib
import secrets
import math
from datetime import datetime
from sahiapi import SahiAPI

# ==================================================
# DK AI MULTI ACCOUNT TRADING SOFTWARE V4.3
# DEMO MODE
# ==================================================

st.set_page_config(
    page_title="DK AI MULTI ACCOUNT TRADING",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

DB = "dk_ai_v33.db"
MAX_CLIENTS = 50
ADMIN_USERNAME = "DUDHKUMAR1985"

BROKERS = [
    "Sahi", "Angel One", "Zerodha", "Upstox",
    "Dhan", "FYERS", "Groww", "Lemon"
]

SYMBOLS = [
    "NIFTY 50", "BANK NIFTY", "SENSEX",
    "FINNIFTY", "MIDCPNIFTY",
    "NATURAL GAS", "CRUDE OIL", "GOLD", "SILVER"
]

# ==================================================
# DATABASE
# ==================================================

def connect():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    hashed = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt.encode(),
        200000
    ).hex()
    return salt, hashed


def verify_password(password, salt, hashed):
    _, entered = hash_password(password, salt)
    return secrets.compare_digest(entered, hashed)


def add_column_if_missing(cur, table, column, definition):
    existing = [
        row["name"]
        for row in cur.execute(
            f"PRAGMA table_info({table})"
        ).fetchall()
    ]

    if column not in existing:
        cur.execute(
            f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
        )


def init_db():
    con = connect()
    cur = con.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS v33_users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        name TEXT,
        salt TEXT,
        password_hash TEXT,
        role TEXT,
        balance REAL DEFAULT 0,
        broker TEXT DEFAULT 'Not Selected',
        status TEXT DEFAULT 'Active'
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS v33_signals(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        symbol TEXT,
        direction TEXT,
        entry REAL,
        sl REAL,
        tp1 REAL,
        tp2 REAL,
        tp3 REAL,
        published TEXT,
        active INTEGER DEFAULT 1
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS v33_brokers(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER UNIQUE,
        broker TEXT,
        api_status TEXT DEFAULT 'Not Connected'
    )
    """)

    add_column_if_missing(
        cur, "v33_users", "risk_pct", "REAL DEFAULT 1.0"
    )
    add_column_if_missing(
        cur, "v33_users", "max_lots", "INTEGER DEFAULT 1"
    )
    add_column_if_missing(
        cur, "v33_signals", "point_value", "REAL DEFAULT 1.0"
    )

    # Preserve existing Admin password.
    admin = cur.execute(
        "SELECT id FROM v33_users WHERE username=?",
        (ADMIN_USERNAME,)
    ).fetchone()

    if not admin:
        old_admin = cur.execute(
            "SELECT id FROM v33_users WHERE role='ADMIN' LIMIT 1"
        ).fetchone()

        if old_admin:
            cur.execute("""
            UPDATE v33_users
            SET username=?, role='ADMIN', status='Active'
            WHERE id=?
            """, (ADMIN_USERNAME, old_admin["id"]))

    con.commit()
    con.close()


init_db()

# ==================================================
# DESIGN
# ==================================================

st.markdown("""
<style>
.stApp {
    background: linear-gradient(135deg, #0F172A, #172554);
    color: #FFFFFF;
}

.main .block-container {
    padding-top: 2rem;
}

.stApp h1,
.stApp h2,
.stApp h3,
.stApp h4,
.stApp p,
.stApp label,
.stApp .stMarkdown {
    color: #FFFFFF !important;
}

/* SIDEBAR */
[data-testid="stSidebar"] {
    background: #E8EEF7 !important;
}

[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] div {
    color: #111827 !important;
}

[data-testid="stSidebar"] button {
    background: #2563EB !important;
    color: #FFFFFF !important;
}

/* INPUTS */
.stTextInput input,
.stNumberInput input,
.stTextArea textarea {
    background: #FFFFFF !important;
    color: #111827 !important;
}

div[data-baseweb="select"] > div {
    background: #FFFFFF !important;
    color: #111827 !important;
}

/* BUTTONS */
div.stButton > button,
div.stFormSubmitButton > button {
    background: #2563EB !important;
    color: #FFFFFF !important;
    border-radius: 8px;
    font-weight: bold;
    min-height: 42px;
}

/* METRICS */
[data-testid="stMetricValue"] {
    color: #38BDF8 !important;
    font-weight: bold;
}

[data-testid="stMetricLabel"] {
    color: #FFFFFF !important;
}

/* SIGNAL CARDS */
.buy-card {
    background: #064E3B;
    color: #FFFFFF;
    padding: 18px;
    border-radius: 12px;
    border-left: 5px solid #22C55E;
}

.sell-card {
    background: #7F1D1D;
    color: #FFFFFF;
    padding: 18px;
    border-radius: 12px;
    border-left: 5px solid #EF4444;
}

.info-card {
    background: #1E293B;
    color: #FFFFFF;
    padding: 18px;
    border-radius: 12px;
    border: 1px solid #475569;
}

/* ALERTS */
[data-testid="stAlert"] p,
[data-testid="stAlert"] span {
    color: #111827 !important;
}
</style>
""", unsafe_allow_html=True)

# ==================================================
# HEADER AND SESSION
# ==================================================

st.title("📈 DK AI MULTI ACCOUNT TRADING SOFTWARE")
st.caption("VERSION 4.3 | MASTER ADMIN | MULTI CLIENT | DEMO MODE")

if "user" not in st.session_state:
    st.session_state.user = None

# ==================================================
# LOGIN
# ==================================================

if st.session_state.user is None:

    st.header("🔐 SECURE LOGIN")

    with st.form("login_form"):
        username = st.text_input("USERNAME")
        password = st.text_input("PASSWORD", type="password")
        login = st.form_submit_button(
            "LOGIN", use_container_width=True
        )

    if login:
        con = connect()

        user = con.execute("""
        SELECT id, username, name, salt,
               password_hash, role, status
        FROM v33_users
        WHERE username=?
        """, (username.strip(),)).fetchone()

        con.close()

        if (
            user
            and user["status"] == "Active"
            and user["salt"]
            and user["password_hash"]
            and verify_password(
                password,
                user["salt"],
                user["password_hash"]
            )
        ):
            st.session_state.user = {
                "id": user["id"],
                "username": user["username"],
                "name": user["name"],
                "role": user["role"]
            }
            st.rerun()
        else:
            st.error("Invalid username or password.")

    st.info("Demo application. Live broker orders are disabled.")
    st.stop()

user = st.session_state.user
uid = user["id"]
role = user["role"]

# ==================================================
# SIDEBAR
# ==================================================

st.sidebar.title("DK AI CONTROL")
st.sidebar.success("LOGIN SUCCESSFUL")
st.sidebar.write("Name: " + str(user["name"]))
st.sidebar.write("Role: " + str(role))

if st.sidebar.button("LOGOUT", use_container_width=True):
    st.session_state.user = None
    st.rerun()

# ==================================================
# ADMIN PANEL
# ==================================================

if role == "ADMIN":

    menu = st.sidebar.radio(
        "ADMIN MENU",
        [
            "Dashboard",
            "Add Client",
            "All Clients",
            "Client Balance",
            "Risk Settings",
            "Signal Control"
        ]
    )

    con = connect()
    cur = con.cursor()

    total = cur.execute("""
    SELECT COUNT(*) AS n FROM v33_users
    WHERE role='CLIENT'
    """).fetchone()["n"]

    active = cur.execute("""
    SELECT COUNT(*) AS n FROM v33_users
    WHERE role='CLIENT' AND status='Active'
    """).fetchone()["n"]

    # DASHBOARD
    if menu == "Dashboard":

        st.header("MASTER ADMIN CONTROL PANEL")

        st.subheader("SAHI API CONNECTION")

        if st.button("TEST SAHI CONNECTION"):
            try:
                config = st.secrets["sahi"]

                api = SahiAPI.from_credentials(
                    key_id=config["api_key"],
                    secret=config["api_secret"]
                )

                profile = api.get_profile()

                st.success("SAHI API CONNECTED SUCCESSFULLY")
                st.write("Account profile received:")
                st.write(profile)

            except Exception as e:
                st.error("SAHI CONNECTION FAILED")
                st.error(str(e))

        signal_count = cur.execute("""
        SELECT COUNT(*) AS n FROM v33_signals
        WHERE active=1
        """).fetchone()["n"]

        a, b, c = st.columns(3)
        a.metric("TOTAL CLIENTS", f"{total}/{MAX_CLIENTS}")
        b.metric("ACTIVE CLIENTS", active)
        c.metric("ACTIVE SIGNALS", signal_count)

        st.markdown("""
        <div class="info-card">
            <h3>System Status: Demo Mode</h3>
            <p>Master Admin Control is ready.</p>
            <p>Live Broker Orders: Disabled</p>
        </div>
        """, unsafe_allow_html=True)

    # ADD CLIENT
    elif menu == "Add Client":

        st.header("ADD NEW CLIENT")

        with st.form("add_client_form"):

            name = st.text_input("CLIENT NAME")
            username = st.text_input("CLIENT USERNAME")
            password = st.text_input("CLIENT PASSWORD", type="password")

            balance = st.number_input(
                "INITIAL BALANCE (INR)",
                min_value=0.0,
                value=25000.0
            )

            broker = st.selectbox("SELECT BROKER", BROKERS)

            risk = st.number_input(
                "RISK PER TRADE (%)",
                min_value=0.1,
                max_value=5.0,
                value=1.0,
                step=0.1
            )

            max_lots = st.number_input(
                "MAXIMUM LOTS",
                min_value=1,
                max_value=100,
                value=1
            )

            add = st.form_submit_button("CREATE CLIENT")

        if add:

            if not name.strip() or not username.strip() or not password:
                st.error("Please complete all required fields.")

            elif len(password) < 8:
                st.error("Password must have at least 8 characters.")

            elif total >= MAX_CLIENTS:
                st.error("Maximum client limit reached.")

            else:
                salt, hashed = hash_password(password)

                try:
                    cur.execute("""
                    INSERT INTO v33_users
                    (username,name,salt,password_hash,role,
                     balance,broker,status,risk_pct,max_lots)
                    VALUES(?,?,?,?,?,?,?,?,?,?)
                    """, (
                        username.strip(),
                        name.strip(),
                        salt,
                        hashed,
                        "CLIENT",
                        balance,
                        broker,
                        "Active",
                        risk,
                        max_lots
                    ))

                    con.commit()
                    st.success("Client created successfully.")
                    st.rerun()

                except sqlite3.IntegrityError:
                    st.error("Username already exists.")

    # ALL CLIENTS
    elif menu == "All Clients":

        st.header("ALL CLIENT ACCOUNTS")

        rows = cur.execute("""
        SELECT id,name,username,balance,broker,status
        FROM v33_users
        WHERE role='CLIENT'
        ORDER BY id
        """).fetchall()

        if not rows:
            st.info("No clients found.")

        for r in rows:

            with st.container(border=True):
                st.subheader(r["name"])

                a, b, c = st.columns(3)
                a.write("Username: " + str(r["username"]))
                b.write("Balance: ₹{:,.2f}".format(r["balance"] or 0))
                c.write("Broker: " + str(r["broker"]))

                st.write("Status: " + str(r["status"]))

                if r["status"] == "Active":
                    if st.button("DEACTIVATE", key=f"off_{r['id']}"):
                        cur.execute(
                            "UPDATE v33_users SET status='Inactive' WHERE id=?",
                            (r["id"],)
                        )
                        con.commit()
                        st.rerun()
                else:
                    if st.button("ACTIVATE", key=f"on_{r['id']}"):
                        cur.execute(
                            "UPDATE v33_users SET status='Active' WHERE id=?",
                            (r["id"],)
                        )
                        con.commit()
                        st.rerun()

    # CLIENT BALANCE
    elif menu == "Client Balance":

        st.header("CLIENT BALANCE MANAGEMENT")

        rows = cur.execute("""
        SELECT id,name,username,balance
        FROM v33_users WHERE role='CLIENT'
        """).fetchall()

        for r in rows:

            with st.container(border=True):
                st.subheader(r["name"])
                st.write("Username: " + str(r["username"]))

                st.metric(
                    "CURRENT BALANCE",
                    "₹{:,.2f}".format(r["balance"] or 0)
                )

                new_balance = st.number_input(
                    "NEW BALANCE",
                    min_value=0.0,
                    value=float(r["balance"] or 0),
                    key=f"balance_{r['id']}"
                )

                if st.button("UPDATE BALANCE", key=f"update_{r['id']}"):
                    cur.execute("""
                    UPDATE v33_users SET balance=?
                    WHERE id=?
                    """, (new_balance, r["id"]))

                    con.commit()
                    st.success("Balance updated.")
                    st.rerun()

    # RISK SETTINGS
    elif menu == "Risk Settings":

        st.header("CLIENT RISK MANAGEMENT")

        rows = cur.execute("""
        SELECT id,name,username,risk_pct,max_lots
        FROM v33_users WHERE role='CLIENT'
        """).fetchall()

        for r in rows:

            with st.container(border=True):
                st.subheader(r["name"])
                st.write("Username: " + str(r["username"]))

                risk = st.number_input(
                    "RISK PER TRADE (%)",
                    min_value=0.1,
                    max_value=5.0,
                    value=float(r["risk_pct"] or 1.0),
                    step=0.1,
                    key=f"risk_{r['id']}"
                )

                lots = st.number_input(
                    "MAXIMUM LOTS",
                    min_value=1,
                    max_value=100,
                    value=int(r["max_lots"] or 1),
                    key=f"lots_{r['id']}"
                )

                if st.button("SAVE RISK SETTINGS", key=f"risk_save_{r['id']}"):
                    cur.execute("""
                    UPDATE v33_users
                    SET risk_pct=?, max_lots=?
                    WHERE id=?
                    """, (risk, lots, r["id"]))

                    con.commit()
                    st.success("Risk settings saved.")
                    st.rerun()

    # SIGNAL CONTROL
    elif menu == "Signal Control":

        st.header("MASTER SIGNAL CONTROL")

        with st.form("signal_form"):

            symbol = st.selectbox("TRADING SYMBOL", SYMBOLS)
            direction = st.selectbox("SIGNAL DIRECTION", ["BUY", "SELL"])

            entry = st.number_input("ENTRY PRICE", min_value=0.0)
            sl = st.number_input("STOP LOSS", min_value=0.0)
            tp1 = st.number_input("TARGET 1", min_value=0.0)
            tp2 = st.number_input("TARGET 2 (OPTIONAL)", min_value=0.0)
            tp3 = st.number_input("TARGET 3 (OPTIONAL)", min_value=0.0)

            point_value = st.number_input(
                "RUPEES PER POINT PER LOT",
                min_value=0.01,
                value=1.0
            )

            publish = st.form_submit_button("PUBLISH SIGNAL TO ALL CLIENTS")

        if publish:

            valid = entry > 0 and sl > 0 and tp1 > 0 and point_value > 0

            if direction == "BUY":
                valid = valid and sl < entry < tp1

                if tp2 > 0:
                    valid = valid and tp2 > tp1

                if tp3 > 0:
                    valid = valid and tp3 > (tp2 if tp2 > 0 else tp1)

            else:
                valid = valid and tp1 < entry < sl

                if tp2 > 0:
                    valid = valid and tp2 < tp1

                if tp3 > 0:
                    valid = valid and tp3 < (tp2 if tp2 > 0 else tp1)

            if not valid:
                st.error("Invalid Entry, Stop Loss or Target values.")

            else:
                cur.execute("UPDATE v33_signals SET active=0")

                cur.execute("""
                INSERT INTO v33_signals
                (symbol,direction,entry,sl,tp1,tp2,tp3,
                 published,active,point_value)
                VALUES(?,?,?,?,?,?,?,?,1,?)
                """, (
                    symbol, direction, entry, sl, tp1, tp2, tp3,
                    datetime.now().strftime("%d-%m-%Y %H:%M:%S"),
                    point_value
                ))

                con.commit()
                st.success("Signal published successfully.")
                st.rerun()

        st.subheader("ACTIVE MASTER SIGNALS")

        signals = cur.execute("""
        SELECT id,symbol,direction,entry,sl,tp1,tp2,tp3,published
        FROM v33_signals
        WHERE active=1 ORDER BY id DESC
        """).fetchall()

        for s in signals:

            with st.container(border=True):
                st.subheader(s["symbol"] + " - " + s["direction"])

                a, b, c = st.columns(3)
                a.metric("ENTRY", s["entry"])
                b.metric("STOP LOSS", s["sl"])
                c.metric("TARGET 1", s["tp1"])

                a, b, c = st.columns(3)
                a.metric("TARGET 2", s["tp2"])
                b.metric("TARGET 3", s["tp3"])
                c.write("Published: " + str(s["published"]))

                if st.button("CANCEL SIGNAL", key=f"cancel_{s['id']}"):
                    cur.execute(
                        "UPDATE v33_signals SET active=0 WHERE id=?",
                        (s["id"],)
                    )
                    con.commit()
                    st.rerun()

    con.close()

# ==================================================
# CLIENT PRIVATE DASHBOARD
# ==================================================

else:

    con = connect()

    client = con.execute("""
    SELECT name,balance,broker,status,risk_pct,max_lots
    FROM v33_users WHERE id=?
    """, (uid,)).fetchone()

    if not client or client["status"] != "Active":
        con.close()
        st.error("Your account is inactive.")
        st.session_state.user = None
        st.stop()

    st.header("MY PRIVATE DASHBOARD")
    st.subheader("Welcome, " + str(client["name"]))

    a, b, c = st.columns(3)

    a.metric(
        "ACCOUNT BALANCE",
        "₹{:,.2f}".format(client["balance"] or 0)
    )

    b.metric(
        "RISK PER TRADE",
        "{:.1f}%".format(client["risk_pct"] or 1.0)
    )

    c.metric(
        "MAXIMUM LOTS",
        int(client["max_lots"] or 1)
    )

    st.header("MASTER SIGNAL BOARD")

    signals = con.execute("""
    SELECT symbol,direction,entry,sl,tp1,tp2,tp3,
           published,point_value
    FROM v33_signals
    WHERE active=1 ORDER BY id DESC
    """).fetchall()

    if not signals:
        st.info("No active master signal.")

    for s in signals:

        css_class = "buy-card" if s["direction"] == "BUY" else "sell-card"

        st.markdown(
            f'<div class="{css_class}">'
            f'<h2>{s["symbol"]} - {s["direction"]}</h2>'
            f'<h3>{s["direction"]} SIGNAL</h3>'
            f'</div>',
            unsafe_allow_html=True
        )

        a, b, c = st.columns(3)
        a.metric("ENTRY", s["entry"])
        b.metric("STOP LOSS", s["sl"])
        c.metric("TARGET 1", s["tp1"])

        a, b, c = st.columns(3)
        a.metric("TARGET 2", s["tp2"])
        b.metric("TARGET 3", s["tp3"])
        c.write("Published: " + str(s["published"]))

        risk_pct = float(client["risk_pct"] or 1.0)
        max_lots = int(client["max_lots"] or 1)
        balance = float(client["balance"] or 0)

        risk_amount = balance * risk_pct / 100

        loss_per_lot = (
            abs(float(s["entry"]) - float(s["sl"]))
            * float(s["point_value"] or 1.0)
        )

        calculated_lots = (
            math.floor(risk_amount / loss_per_lot)
            if loss_per_lot > 0 else 0
        )

        suggested_lots = min(calculated_lots, max_lots)

        st.subheader("DEMO AUTO LOT CALCULATOR")

        x, y, z = st.columns(3)
        x.metric("RISK AMOUNT", "₹{:,.2f}".format(risk_amount))
        y.metric("LOSS PER LOT", "₹{:,.2f}".format(loss_per_lot))
        z.metric("SUGGESTED LOTS", suggested_lots)

        if suggested_lots < 1:
            st.warning("Risk budget is insufficient for one lot.")
        else:
            st.success("Demo lot calculation completed.")

    st.divider()
    st.header("MY BROKER SETTINGS")
    st.write("Current Broker: " + str(client["broker"]))

    broker = st.selectbox(
        "SELECT BROKER",
        BROKERS,
        index=BROKERS.index(client["broker"])
        if client["broker"] in BROKERS else 0
    )

    if st.button("SAVE BROKER SELECTION"):
        con.execute("""
        UPDATE v33_users SET broker=? WHERE id=?
        """, (broker, uid))

        con.execute("""
        INSERT INTO v33_brokers(user_id,broker,api_status)
        VALUES(?,?,'Not Connected')
        ON CONFLICT(user_id) DO UPDATE SET
        broker=excluded.broker,
        api_status='Not Connected'
        """, (uid, broker))

        con.commit()
        st.success("Broker selection saved.")
        st.rerun()

    st.warning(
        "Demo Mode: Live Market Data and Real Broker Orders are not connected."
    )

    con.close()

# ==================================================
# FOOTER
# ==================================================

st.divider()
st.caption(
    "DK AI MULTI ACCOUNT TRADING SOFTWARE | V4.3 | DEMO MODE"
)