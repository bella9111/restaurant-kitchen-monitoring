import os
from datetime import datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

# ---------------------------------------------------------------------------
# Page setup
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Today's kitchen menu",
    page_icon="🍳",
    layout="wide",
    initial_sidebar_state="expanded",
)

WARN_MINUTES = 15  # the service_alerts view flags orders at 15 min or more

C = {
    "paper": "#fff7e0",      # butter
    "card": "#ffffff",
    "ink": "#3b2a20",        # coffee
    "muted": "#8a7566",
    "line": "#e9d9b8",
    "tomato": "#e63946",
    "basil": "#2e9e5b",
    "mustard": "#f59f00",
    "sky": "#3a86ff",
    "berry": "#c2185b",
}
PALETTE = [C["tomato"], C["mustard"], C["basil"], C["sky"], C["berry"], "#ff7f50", "#8d6e63", "#26a69a"]

# ---------------------------------------------------------------------------
# Sidebar controls
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 📝 Order pad")
    critical_minutes = st.slider(
        "🔥 Burning above (minutes)", WARN_MINUTES + 1, 45, 25,
        help="Orders slower than this are marked as burning. Spicy starts at 15 minutes.",
    )
    st.markdown("---")
    auto_refresh = st.toggle("🔄 Live refresh", value=True)
    refresh_secs = st.select_slider(
        "Refresh every", options=[10, 15, 30, 60], value=15,
        disabled=not auto_refresh, format_func=lambda s: f"{s} sec",
    )
    if st.button("🍳 Refresh now", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

# ---------------------------------------------------------------------------
# Styling
# ---------------------------------------------------------------------------
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fredoka:wght@400;500;600;700&family=Nunito:wght@400;600;700;800&family=Caveat:wght@600;700&display=swap');

html, body, [class*="css"], .stApp { font-family: 'Nunito', sans-serif; }
.stApp { background: __paper__; color: __ink__; }
[data-testid="stHeader"] { background: transparent; }
#MainMenu, footer { visibility: hidden; }
.block-container { padding-top: 1.2rem; max-width: 1180px; }
h1, h2, h3, h4, label, p, span, div { color: __ink__; }
h1, h2, h3, h4 { font-family: 'Fredoka', sans-serif; }

/* sidebar = order pad */
[data-testid="stSidebar"] {
  background: #ffffff; border-right: 3px dashed __tomato__;
}
.stButton > button {
  background: __tomato__; color: #fff !important; border: 2px solid __ink__;
  border-radius: 14px; font-family: 'Fredoka', sans-serif; font-weight: 600;
  box-shadow: 3px 3px 0 __ink__;
}
.stButton > button:hover { background: __mustard__; color: __ink__ !important; }
.stDownloadButton > button {
  background: __basil__; color: #fff !important; border: 2px solid __ink__;
  border-radius: 14px; font-family: 'Fredoka', sans-serif; font-weight: 600; box-shadow: 3px 3px 0 __ink__;
}

/* tabs as pill stickers */
.stTabs [data-baseweb="tab-list"] { gap: 10px; border-bottom: 0; }
.stTabs [data-baseweb="tab"] {
  background: #fff; border: 2px solid __ink__; border-radius: 999px; padding: 8px 20px;
  font-family: 'Fredoka', sans-serif; font-weight: 600; font-size: 1.05rem; height: auto;
}
.stTabs [aria-selected="true"] { background: __mustard__; box-shadow: 3px 3px 0 __ink__; }
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display: none; }

/* header */
.gingham {
  height: 34px; border-radius: 14px 14px 0 0; border: 3px solid __ink__; border-bottom: 0;
  background-color: #fff;
  background-image: linear-gradient(90deg, rgba(230,57,70,.55) 50%, transparent 50%),
                    linear-gradient(rgba(230,57,70,.55) 50%, transparent 50%);
  background-size: 28px 28px;
}
.hero {
  position: relative; background: #fff; border: 3px solid __ink__; border-radius: 0 0 14px 14px;
  padding: 26px 30px 24px; text-align: center; margin-bottom: 22px; box-shadow: 6px 6px 0 __ink__;
}
.hero .small { font-family: 'Caveat', cursive; font-size: 1.6rem; color: __tomato__; font-weight: 700; }
.hero h1 { font-size: clamp(2.2rem, 5vw, 3.6rem); margin: 0; line-height: 1.05; }
.hero .tag { color: __muted__; margin-top: 6px; }
.float { position: absolute; font-size: 2.6rem; filter: drop-shadow(2px 3px 0 rgba(59,42,32,.25)); }
.f1 { left: 4%; top: 18px; transform: rotate(-14deg); }
.f2 { left: 14%; bottom: 10px; transform: rotate(10deg); font-size: 2.1rem; }
.f3 { right: 5%; top: 14px; transform: rotate(12deg); }
.f4 { right: 15%; bottom: 8px; transform: rotate(-9deg); font-size: 2.1rem; }
@media (max-width: 700px) { .f2, .f4 { display: none; } .float { font-size: 1.8rem; } }

/* chef's mood sticker */
.mood {
  display: flex; align-items: center; gap: 18px; flex-wrap: wrap;
  background: var(--mood); border: 3px solid __ink__; border-radius: 18px; padding: 16px 24px;
  margin-bottom: 22px; box-shadow: 5px 5px 0 __ink__; transform: rotate(-0.6deg);
}
.mood .face { font-size: 3.2rem; }
.mood .t { font-family: 'Fredoka', sans-serif; font-weight: 700; font-size: clamp(1.5rem, 3vw, 2.2rem); color: #fff; line-height: 1.1; }
.mood .s { color: #fff; font-weight: 600; }
.mood .time { margin-left: auto; text-align: right; color: #fff; font-family: 'Caveat', cursive; font-size: 1.4rem; line-height: 1.1; }
.mood .time b { color: #fff; font-family: 'Fredoka', sans-serif; font-size: 1.6rem; }

/* menu card */
.menu {
  background: #fff; border: 3px solid __ink__; border-radius: 18px; padding: 20px 26px 12px;
  box-shadow: 5px 5px 0 __ink__; margin-bottom: 22px;
}
.menu .title { font-family: 'Fredoka', sans-serif; font-weight: 700; font-size: 1.5rem; text-align: center; }
.menu .sub { font-family: 'Caveat', cursive; color: __tomato__; font-size: 1.35rem; text-align: center; margin-bottom: 10px; }
.item { display: flex; align-items: baseline; gap: 8px; padding: 9px 0; }
.item .emo { font-size: 1.5rem; width: 2rem; text-align: center; }
.item .nm { font-weight: 800; font-size: 1.12rem; }
.item .note { color: __muted__; font-size: .85rem; margin-left: 4px; }
.item .dots { flex: 1; border-bottom: 3px dotted __line__; transform: translateY(-4px); min-width: 20px; }
.item .val { font-family: 'Fredoka', sans-serif; font-weight: 700; font-size: 1.3rem; }
.badge {
  display: inline-block; border: 2px solid __ink__; border-radius: 999px; padding: 1px 10px;
  font-size: .8rem; font-weight: 800; margin-left: 8px; background: var(--b); color: #fff;
  transform: rotate(-3deg);
}

/* section title */
.sec { font-family: 'Fredoka', sans-serif; font-weight: 700; font-size: 1.5rem; margin: 6px 0 8px; }
.sec .stk {
  display: inline-block; background: #fff; border: 2px solid __ink__; border-radius: 50%;
  width: 2.6rem; height: 2.6rem; line-height: 2.3rem; text-align: center; margin-right: 8px;
  box-shadow: 2px 2px 0 __ink__; transform: rotate(-8deg);
}

/* plates (stations) */
.plates { display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 16px; margin: 6px 0 20px; }
.plate {
  background: #fff; border: 3px solid __ink__; border-radius: 20px; padding: 14px 16px;
  text-align: center; box-shadow: 4px 4px 0 __ink__;
}
.plate:nth-child(odd) { transform: rotate(-1deg); }
.plate:nth-child(even) { transform: rotate(1deg); }
.plate .big { font-size: 2.6rem; }
.plate .name { font-family: 'Fredoka', sans-serif; font-weight: 600; font-size: 1.1rem; }
.plate .count { font-family: 'Fredoka', sans-serif; font-weight: 700; font-size: 2rem; }
.plate .unit { color: __muted__; font-size: .85rem; }
.bar { height: 12px; background: #f3ead2; border: 2px solid __ink__; border-radius: 99px; overflow: hidden; margin-top: 8px; }
.bar > i { display: block; height: 100%; }

[data-testid="stDataFrame"] { border: 3px solid __ink__; border-radius: 14px; overflow: hidden; }
</style>
"""
for key, value in C.items():
    CSS = CSS.replace(f"__{key}__", value)
st.markdown(CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
@st.cache_resource
def get_engine():
    url = URL.create(
        "postgresql+psycopg2",
        username=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD", "postgres"),
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        database=os.getenv("POSTGRES_DB", "kitchen_db"),
    )
    return create_engine(url, pool_pre_ping=True)


@st.cache_data(ttl=10)
def load(query: str) -> pd.DataFrame:
    return pd.read_sql(query, get_engine())


def load_all():
    category = load(
        "SELECT * FROM category_prep_performance ORDER BY avg_prep_minutes DESC NULLS LAST"
    )
    station = load(
        "SELECT * FROM station_queue_summary ORDER BY active_queue_orders DESC, kitchen_station"
    )
    alerts = load(
        "SELECT * FROM service_alerts ORDER BY prep_duration_minutes DESC LIMIT 500"
    )
    return category, station, alerts


try:
    category_all, station_all, alerts_all = load_all()
except Exception as exc:  # noqa: BLE001
    st.error(
        "😵 Can't reach the kitchen database. Check POSTGRES_HOST, POSTGRES_PORT, "
        "POSTGRES_DB, POSTGRES_USER and POSTGRES_PASSWORD, then press Refresh now."
    )
    st.caption(f"Details: {exc}")
    st.stop()

with st.sidebar:
    st.markdown("---")
    sel_categories = st.multiselect(
        "🍴 Courses (categories)", sorted(category_all["menu_category"].dropna().unique()),
        placeholder="All courses",
    )
    sel_stations = st.multiselect(
        "👨‍🍳 Stations", sorted(station_all["kitchen_station"].dropna().unique()),
        placeholder="All stations",
    )

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
FOOD_EMOJI = [
    (("pizza",), "🍕"), (("burger", "sandwich", "برجر"), "🍔"), (("pasta", "spaghetti", "noodle", "باستا"), "🍝"),
    (("salad", "veg", "سلطة"), "🥗"), (("soup", "شوربة"), "🍲"), (("sushi", "fish", "seafood", "سمك"), "🍣"),
    (("steak", "meat", "bbq", "lamb", "beef", "لحم"), "🥩"), (("chicken", "poultry", "فراخ", "دجاج"), "🍗"),
    (("grill", "sear", "مشوي"), "🔥"), (("fry", "fries", "fried", "مقلي"), "🍟"),
    (("dessert", "sweet", "cake", "حلو"), "🍰"), (("ice", "gelato"), "🍨"),
    (("coffee", "espresso", "قهوة"), "☕"), (("juice", "drink", "beverage", "soda", "مشروب"), "🥤"),
    (("bar", "cocktail"), "🍹"), (("bread", "bake", "pastry", "عيش"), "🥖"), (("breakfast", "egg", "فطار"), "🍳"),
    (("rice", "ارز", "أرز"), "🍚"), (("taco", "mex"), "🌮"), (("appetizer", "starter", "mezze", "مقبلات"), "🥟"),
    (("cold", "prep"), "🥒"), (("hot", "saute", "sauté"), "🍳"), (("pass", "expo"), "🛎️"),
]


def food_emoji(name) -> str:
    n = str(name).lower()
    for keys, emoji in FOOD_EMOJI:
        if any(k in n for k in keys):
            return emoji
    return "🍽️"


def level_color(minutes: float) -> str:
    if minutes >= critical_minutes:
        return C["tomato"]
    if minutes >= WARN_MINUTES:
        return C["mustard"]
    return C["basil"]


def style_fig(fig, height):
    fig.update_layout(
        template="plotly_white", height=height,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Nunito, sans-serif", color=C["ink"], size=14),
        margin=dict(l=10, r=40, t=10, b=10),
    )
    fig.update_xaxes(gridcolor=C["line"], zeroline=False)
    fig.update_yaxes(gridcolor=C["line"], zeroline=False)
    return fig


def section(emoji, title):
    st.markdown(f'<div class="sec"><span class="stk">{emoji}</span>{title}</div>', unsafe_allow_html=True)


def item(emoji, name, value, note="", badge=None, badge_color=None, color=None):
    b = f'<span class="badge" style="--b:{badge_color}">{badge}</span>' if badge else ""
    n = f'<span class="note">{note}</span>' if note else ""
    vstyle = f' style="color:{color}"' if color else ""
    return (
        f'<div class="item"><span class="emo">{emoji}</span><span class="nm">{name}</span>{n}{b}'
        f'<span class="dots"></span><span class="val"{vstyle}>{value}</span></div>'
    )


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
@st.fragment(run_every=refresh_secs if auto_refresh else None)
def dashboard():
    category, station, alerts = load_all()

    if sel_categories:
        category = category[category["menu_category"].isin(sel_categories)]
        if "menu_category" in alerts.columns:
            alerts = alerts[alerts["menu_category"].isin(sel_categories)]
    if sel_stations:
        station = station[station["kitchen_station"].isin(sel_stations)]
        if "kitchen_station" in alerts.columns:
            alerts = alerts[alerts["kitchen_station"].isin(sel_stations)]

    if category.empty:
        st.info("🥄 Nothing on the menu for these filters. Clear a filter in the order pad to see more.")
        return

    total_orders = int(category["total_orders"].sum())
    weights = category["total_orders"].fillna(0)
    avg_prep = (
        float((category["avg_prep_minutes"] * weights).sum() / weights.sum())
        if weights.sum() > 0 else float(category["avg_prep_minutes"].mean())
    )
    active_queue = int(station["active_queue_orders"].sum()) if not station.empty else 0

    alerts = alerts.copy()
    alerts["level"] = alerts["prep_duration_minutes"].apply(
        lambda m: "🔥 Burning" if m >= critical_minutes else "🌶️ Spicy"
    )
    n_alerts = len(alerts)
    n_burning = int((alerts["prep_duration_minutes"] >= critical_minutes).sum())

    # Hero
    st.markdown(
        """<div class="gingham"></div>
<div class="hero">
<span class="float f1">🍕</span><span class="float f2">🥗</span><span class="float f3">🍔</span><span class="float f4">🧁</span>
<div class="small">fresh from the pass</div>
<h1>Today's Kitchen Menu</h1>
<div class="tag">Prep times, station queues and slow orders, served live.</div>
</div>""",
        unsafe_allow_html=True,
    )

    # Chef's mood
    if avg_prep < WARN_MINUTES * 0.6:
        face, title, sub, mood = "😎", "Service is smooth", "Orders are leaving the pass on time.", C["basil"]
    elif avg_prep < WARN_MINUTES:
        face, title, sub, mood = "😅", "Getting busy", "Average prep time is close to the 15 minute limit.", C["mustard"]
    else:
        face, title, sub, mood = "🥵", "Kitchen is backed up", "Average prep time is over the 15 minute limit.", C["tomato"]
    st.markdown(
        f"""<div class="mood" style="--mood:{mood}">
<div class="face">{face}</div>
<div><div class="t">Chef's mood: {title}</div><div class="s">{sub}</div></div>
<div class="time">last stirred<br><b>{datetime.now():%H:%M:%S}</b></div>
</div>""",
        unsafe_allow_html=True,
    )

    # Today's numbers as a menu
    burn_note = f"{n_burning:,} burning" if n_burning else "all under control"
    st.markdown(
        '<div class="menu"><div class="title">📋 Today\'s numbers</div><div class="sub">chef\'s recommendations</div>'
        + item("🍽️", "Orders served", f"{total_orders:,}", "all courses")
        + item("⏱️", "Average prep time", f"{avg_prep:.1f} min", "weighted by orders", color=level_color(avg_prep))
        + item("🛎️", "Orders in queue", f"{active_queue:,}", "waiting at stations")
        + item("🚨", "Slow orders", f"{n_alerts:,}", burn_note,
               color=C["tomato"] if n_burning else (C["mustard"] if n_alerts else C["basil"]))
        + "</div>",
        unsafe_allow_html=True,
    )

    tab_menu, tab_station, tab_alerts = st.tabs(
        ["🍽️ The menu", "👨‍🍳 Stations", f"🚨 Slow orders ({n_alerts})"]
    )

    # ---- Menu (categories)
    with tab_menu:
        ranked = category.sort_values("avg_prep_minutes", ascending=True)
        rows = ""
        for _, r in ranked.iterrows():
            m = float(r["avg_prep_minutes"])
            if m >= WARN_MINUTES:
                badge, bc = "🐢 slow", C["tomato"]
            elif m >= WARN_MINUTES * 0.6:
                badge, bc = "👌 steady", C["mustard"]
            else:
                badge, bc = "⚡ quick", C["basil"]
            rows += item(
                food_emoji(r["menu_category"]), r["menu_category"], f"{m:.1f} min",
                f"{int(r['total_orders']):,} orders", badge, bc, level_color(m),
            )
        st.markdown(
            '<div class="menu"><div class="title">🍴 Prep time by course</div>'
            '<div class="sub">from quickest to slowest</div>' + rows + "</div>",
            unsafe_allow_html=True,
        )

        left, right = st.columns([1.5, 1], gap="large")
        with left:
            section("📊", "Prep time chart")
            bars = go.Figure(go.Bar(
                x=ranked["avg_prep_minutes"],
                y=[f"{food_emoji(n)} {n}" for n in ranked["menu_category"]],
                orientation="h",
                marker=dict(color=[level_color(v) for v in ranked["avg_prep_minutes"]],
                            line=dict(color=C["ink"], width=2)),
                text=[f"{v:.1f} min" for v in ranked["avg_prep_minutes"]],
                textposition="outside", cliponaxis=False,
                customdata=ranked["total_orders"],
                hovertemplate="%{y}<br>%{x:.1f} min avg<br>%{customdata:,} orders<extra></extra>",
            ))
            bars.add_vline(x=WARN_MINUTES, line_dash="dash", line_color=C["tomato"],
                           annotation_text="15 min", annotation_font_color=C["tomato"])
            bars.update_xaxes(title="Average minutes")
            st.plotly_chart(style_fig(bars, max(340, 48 * len(ranked) + 80)), use_container_width=True)

        with right:
            section("🍩", "Share of orders")
            donut = go.Figure(go.Pie(
                labels=[f"{food_emoji(n)} {n}" for n in category["menu_category"]],
                values=category["total_orders"], hole=0.55, sort=True, textinfo="percent",
                marker=dict(colors=PALETTE, line=dict(color=C["ink"], width=2)),
            ))
            donut.update_layout(legend=dict(font=dict(size=12)))
            st.plotly_chart(style_fig(donut, 360), use_container_width=True)

            section("🌡️", "Average prep time")
            axis_max = max(30, critical_minutes * 1.2, avg_prep * 1.2)
            gauge = go.Figure(go.Indicator(
                mode="gauge+number", value=avg_prep,
                number=dict(suffix=" min", font=dict(size=38, family="Fredoka")),
                gauge=dict(
                    axis=dict(range=[0, axis_max], tickcolor=C["ink"]),
                    bar=dict(color=level_color(avg_prep), thickness=0.3),
                    bgcolor="#f3ead2", borderwidth=2, bordercolor=C["ink"],
                    threshold=dict(line=dict(color=C["tomato"], width=5), thickness=0.85, value=critical_minutes),
                ),
            ))
            st.plotly_chart(style_fig(gauge, 250), use_container_width=True)
            st.caption(f"The red line marks the burning level ({critical_minutes} min).")

    # ---- Stations
    with tab_station:
        section("👨‍🍳", "Station queues")
        if station.empty:
            st.info("🥄 No stations match these filters.")
        else:
            peak = max(int(station["active_queue_orders"].max()), 1)
            plates = ""
            for _, r in station.iterrows():
                q = int(r["active_queue_orders"])
                share = q / peak
                color = C["basil"] if q == 0 or share < 0.4 else (C["mustard"] if share < 0.75 else C["tomato"])
                plates += (
                    f'<div class="plate"><div class="big">{food_emoji(r["kitchen_station"])}</div>'
                    f'<div class="name">{r["kitchen_station"]}</div>'
                    f'<div class="count" style="color:{color}">{q}</div><div class="unit">orders in queue</div>'
                    f'<div class="bar"><i style="width:{max(share * 100, 4 if q else 0):.0f}%;background:{color}"></i></div></div>'
                )
            st.markdown('<div class="plates">' + plates + "</div>", unsafe_allow_html=True)

            section("📊", "Queue length chart")
            ordered = station.sort_values("active_queue_orders", ascending=False)
            sbar = go.Figure(go.Bar(
                x=[f"{food_emoji(n)} {n}" for n in ordered["kitchen_station"]],
                y=ordered["active_queue_orders"],
                marker=dict(color=PALETTE * 3, line=dict(color=C["ink"], width=2)),
                text=ordered["active_queue_orders"], textposition="outside", cliponaxis=False,
            ))
            sbar.update_yaxes(title="Orders in queue")
            st.plotly_chart(style_fig(sbar, 380), use_container_width=True)

            if int(station["active_queue_orders"].sum()) == 0:
                st.caption("🧽 All queues are empty. Completed orders drop out of the queue count.")

    # ---- Slow orders
    with tab_alerts:
        section("🚨", "Slow orders")
        if alerts.empty:
            st.success("🎉 No orders have gone over 15 minutes. Chef's kiss!")
        else:
            c1, c2 = st.columns([2, 1])
            query = c1.text_input("🔎 Search", placeholder="Search any value, for example a station or a dish")
            level = c2.segmented_control(
                "Show", ["All", "Burning only"], default="All", label_visibility="collapsed"
            ) or "All"

            view = alerts
            if level == "Burning only":
                view = view[view["prep_duration_minutes"] >= critical_minutes]
            if query:
                mask = view.astype(str).apply(
                    lambda col: col.str.contains(query, case=False, na=False)
                ).any(axis=1)
                view = view[mask]

            view = view[["level"] + [c for c in view.columns if c != "level"]]
            st.dataframe(
                view, use_container_width=True, hide_index=True, height=480,
                column_config={
                    "level": st.column_config.TextColumn("Heat", width="small"),
                    "prep_duration_minutes": st.column_config.ProgressColumn(
                        "Prep time (min)", min_value=0,
                        max_value=float(max(alerts["prep_duration_minutes"].max(), critical_minutes)),
                        format="%.1f",
                    ),
                },
            )
            st.download_button(
                "📥 Download as CSV",
                view.to_csv(index=False).encode("utf-8"),
                file_name=f"slow_orders_{datetime.now():%Y%m%d_%H%M}.csv",
                mime="text/csv",
            )


dashboard()