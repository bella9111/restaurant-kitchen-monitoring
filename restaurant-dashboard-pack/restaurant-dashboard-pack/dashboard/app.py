import os
import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import create_engine

st.set_page_config(page_title="Restaurant Kitchen Monitoring", page_icon="🍽️", layout="wide")

DB_HOST = os.getenv("POSTGRES_HOST", "postgres")
DB_PORT = os.getenv("POSTGRES_PORT", "5432")
DB_NAME = os.getenv("POSTGRES_DB", "kitchen_db")
DB_USER = os.getenv("POSTGRES_USER", "postgres")
DB_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")

engine = create_engine(
    f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

@st.cache_data(ttl=10)
def load(query: str) -> pd.DataFrame:
    return pd.read_sql(query, engine)

st.title("Restaurant Kitchen Monitoring")
st.caption("متابعة تجهيز الطلبات: متوسط التحضير، طول الطابور، وتنبيهات تجاوز الحد")

category = load("""
    SELECT * FROM category_prep_performance
    ORDER BY avg_prep_minutes DESC NULLS LAST
""")
station = load("""
    SELECT * FROM station_queue_summary
    ORDER BY active_queue_orders DESC, kitchen_station
""")
alerts = load("""
    SELECT * FROM service_alerts
    ORDER BY prep_duration_minutes DESC
    LIMIT 50
""")

col1, col2, col3 = st.columns(3)
col1.metric("إجمالي الطلبات", f"{int(category['total_orders'].sum()):,}")
col2.metric("متوسط التحضير العام", f"{category['avg_prep_minutes'].mean():.2f} دقيقة")
col3.metric("طلبات فوق الحد", f"{len(alerts):,}")

st.subheader("متوسط وقت التحضير حسب الفئة")
fig = px.bar(
    category.sort_values("avg_prep_minutes", ascending=True),
    x="avg_prep_minutes",
    y="menu_category",
    orientation="h",
    labels={"avg_prep_minutes": "متوسط الدقائق", "menu_category": "الفئة"},
    color="avg_prep_minutes",
    color_continuous_scale="Blues",
)
st.plotly_chart(fig, use_container_width=True)

st.subheader("طول الطابور حسب المحطة")
fig2 = px.bar(
    station,
    x="kitchen_station",
    y="active_queue_orders",
    labels={"active_queue_orders": "طلبات قيد التحضير", "kitchen_station": "المحطة"},
    color="active_queue_orders",
    color_continuous_scale="Oranges",
)
st.plotly_chart(fig2, use_container_width=True)

st.subheader("تنبيهات تجاوز حد الخدمة (15 دقيقة)")
if alerts.empty:
    st.info("لا توجد طلبات تجاوزت الحد حاليًا.")
else:
    st.dataframe(alerts, use_container_width=True, hide_index=True)

st.caption("ملاحظة: القيم التاريخية تعني أن active_queue_orders قد تكون صفرًا بعد اكتمال كل الطلبات.")
