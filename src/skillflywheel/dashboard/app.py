from __future__ import annotations

import pandas as pd
import streamlit as st

from skillflywheel.config import Config
from skillflywheel.storage import SQLiteRepository

st.set_page_config(page_title="SkillFlywheel", layout="wide")
st.title("SkillFlywheel")

repository = SQLiteRepository(Config.from_env().db_path)
skills_tab, executions_tab, savings_tab = st.tabs(
    ["Skills", "Execution history", "Measured savings"]
)

with skills_tab:
    st.subheader("Saved skills")
    skills = repository.list_skills()
    st.dataframe(pd.DataFrame(skills), use_container_width=True)

with executions_tab:
    st.subheader("Execution history")
    executions = repository.list_executions()
    st.dataframe(pd.DataFrame(executions), use_container_width=True)

with savings_tab:
    st.subheader("Measured savings")
    samples = repository.list_benchmarks()
    if not samples:
        st.info("No measured benchmark samples.")
    else:
        st.dataframe(pd.DataFrame(samples), use_container_width=True)
