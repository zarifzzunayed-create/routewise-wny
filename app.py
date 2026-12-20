"""RouteWise WNY - entry point.

Run with:   streamlit run app.py

This file only sets up the page and the navigation between pages:
  - app_pages/planner.py       the driver's route planner (default page)
  - app_pages/research_lab.py  compare route algorithms without changing the route
"""
import streamlit as st

from routewise.ui_services import data_sources_sidebar, init_state

st.set_page_config(page_title="RouteWise WNY", page_icon="🚚", layout="wide")
init_state()

page = st.navigation(
    [
        st.Page("app_pages/planner.py", title="Route Planner", icon="🚚", default=True),
        st.Page("app_pages/research_lab.py", title="Research Lab", icon="🧪"),
    ]
)
data_sources_sidebar()
page.run()
