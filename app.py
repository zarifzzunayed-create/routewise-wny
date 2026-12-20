"""RouteWise WNY - entry point.

Run with:   streamlit run app.py

This file sets up the page, the shared look (routewise/ui/styles.py), session
state, and the navigation between pages:
  - app_pages/planner.py       the driver's route planner (default page)
  - app_pages/research_lab.py  compare route algorithms without changing the route
"""
import streamlit as st

from routewise.ui.styles import apply_styles
from routewise.ui_services import init_state

st.set_page_config(page_title="RouteWise WNY", page_icon=":material/route:", layout="wide")
init_state()
apply_styles()

page = st.navigation(
    [
        st.Page("app_pages/planner.py", title="Route planner", icon=":material/route:", default=True),
        st.Page("app_pages/research_lab.py", title="Research Lab", icon=":material/science:"),
    ]
)
page.run()
