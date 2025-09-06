#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test Navigation for TikTok Market Analyzer
Simple test to check if navigation works
"""

import streamlit as st
import pandas as pd

# Set page config
st.set_page_config(
    page_title="Navigation Test",
    page_icon="🧪",
    layout="wide"
)

def test_detail_page():
    """Test detail page"""
    st.title("📦 หน้ารายละเอียด")
    st.write("คุณอยู่ในหน้ารายละเอียดแล้ว!")
    
    if st.button("🔙 กลับไปหน้าหลัก"):
        st.session_state.page = "main"
        st.rerun()

def test_main_page():
    """Test main page"""
    st.title("🏠 หน้าหลัก")
    
    # Show current state
    st.write(f"Current page state: {st.session_state.get('page', 'main')}")
    
    # Test buttons
    if st.button("🔍 ไปหน้ารายละเอียด (วิธีที่ 1)"):
        st.session_state.page = "detail"
        st.write("กำลังไป...")
        st.rerun()
    
    st.write("หรือ")
    
    # Alternative method with selectbox
    page_choice = st.selectbox(
        "เลือกหน้าที่ต้องการไป:",
        options=["main", "detail"],
        index=0 if st.session_state.get('page', 'main') == 'main' else 1,
        key="page_selector"
    )
    
    if page_choice != st.session_state.get('page', 'main'):
        st.session_state.page = page_choice
        st.rerun()
    
    # Show debug info
    st.write("---")
    st.write("Debug Information:")
    st.write(f"Session state: {dict(st.session_state)}")

def main():
    # Initialize session state
    if 'page' not in st.session_state:
        st.session_state.page = "main"
    
    # Debug sidebar
    st.sidebar.write("🔧 Debug Panel")
    st.sidebar.write(f"Current page: {st.session_state.page}")
    
    # Force page change buttons
    if st.sidebar.button("Force Main"):
        st.session_state.page = "main"
    
    if st.sidebar.button("Force Detail"):
        st.session_state.page = "detail"
    
    # Show appropriate page
    if st.session_state.page == "detail":
        test_detail_page()
    else:
        test_main_page()

if __name__ == "__main__":
    main()