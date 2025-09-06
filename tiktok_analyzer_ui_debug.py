#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TikTok Market Analyzer - Debug Version
----------------------------------------------------------------------------
Debug version with extensive logging to identify navigation button issues
"""

import streamlit as st
import pandas as pd
import numpy as np
import json
import time
from pathlib import Path
from typing import List, Optional, Dict
import plotly.express as px
import plotly.graph_objects as go
import requests
from PIL import Image
import io

# Import functions from the existing analyzer
try:
    from tiktok_market_analyzer_interactive import (
        load_and_clean_excel, 
        filter_by_keywords, 
        score_market_opportunity,
        detect_category_from_filename,
        CATEGORY_PRESETS,
        FALLBACK_DEFAULT,
        PARQUET_AVAILABLE
    )
except ImportError as e:
    st.error(f"ไม่สามารถโหลดโมดูลวิเคราะห์ได้: {e}")
    st.stop()

# Set page config
st.set_page_config(
    page_title="TikTok Market Analyzer - Debug",
    page_icon="🐛",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        text-align: center;
        color: #FF6B6B;
        margin-bottom: 2rem;
    }
    .debug-header {
        font-size: 1.2rem;
        font-weight: bold;
        color: #FF4500;
        background-color: #FFF3E0;
        padding: 10px;
        border-left: 4px solid #FF4500;
        margin: 10px 0;
    }
    .debug-info {
        background-color: #F0F8FF;
        padding: 10px;
        border-left: 4px solid #1E90FF;
        margin: 5px 0;
        font-family: monospace;
    }
    .section-header {
        font-size: 1.5rem;
        font-weight: bold;
        color: #4ECDC4;
        margin-top: 2rem;
        margin-bottom: 1rem;
    }
</style>
""", unsafe_allow_html=True)

def debug_log(message, level="INFO"):
    """Add debug logging with timestamp"""
    timestamp = pd.Timestamp.now().strftime('%H:%M:%S.%f')[:-3]
    debug_key = f"debug_log_{timestamp.replace(':', '').replace('.', '')}"
    
    if level == "ERROR":
        st.error(f"🐛 DEBUG [{timestamp}] ERROR: {message}")
    elif level == "WARNING":
        st.warning(f"🐛 DEBUG [{timestamp}] WARN: {message}")
    else:
        st.info(f"🐛 DEBUG [{timestamp}] {level}: {message}")

def debug_session_state():
    """Display current session state for debugging"""
    with st.expander("🔍 Current Session State Debug", expanded=True):
        st.markdown('<div class="debug-info">', unsafe_allow_html=True)
        
        st.write("**Session State Keys:**")
        for key in sorted(st.session_state.keys()):
            if key.startswith('_'):  # Skip internal Streamlit keys
                continue
            value = st.session_state[key]
            if isinstance(value, (pd.DataFrame, pd.Series)):
                st.write(f"- `{key}`: DataFrame/Series with {len(value)} items")
            elif hasattr(value, '__len__') and len(str(value)) > 100:
                st.write(f"- `{key}`: {type(value).__name__} (length: {len(str(value))})")
            else:
                st.write(f"- `{key}`: {value} ({type(value).__name__})")
        
        st.markdown('</div>', unsafe_allow_html=True)

def get_excel_files() -> List[Path]:
    """Get all Excel files from DataInput folder"""
    data_input_path = Path("./DataInput")
    if not data_input_path.exists():
        data_input_path.mkdir(parents=True, exist_ok=True)
        return []
    
    excel_files = list(data_input_path.glob("*.xlsx"))
    return sorted(excel_files, key=lambda x: x.stat().st_mtime, reverse=True)

def format_number(num):
    """Format large numbers for display"""
    if pd.isna(num) or num == 0:
        return "0"
    
    if num >= 1_000_000:
        return f"{num/1_000_000:.1f}M"
    elif num >= 1_000:
        return f"{num/1_000:.1f}K"
    else:
        return f"{num:.1f}"

@st.cache_data(ttl=3600)
def load_image_from_url(url: str, timeout: int = 10):
    """Load image from URL with caching and error handling"""
    if pd.isna(url) or not url or not isinstance(url, str):
        return None
    
    try:
        url = url.strip()
        if not url.startswith(('http://', 'https://')):
            return None
            
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        response = requests.get(url, timeout=timeout, headers=headers)
        response.raise_for_status()
        
        image = Image.open(io.BytesIO(response.content))
        
        if image.mode in ('RGBA', 'LA', 'P'):
            image = image.convert('RGB')
            
        return image
        
    except Exception:
        return None

def display_product_image(url: str, size: tuple = (100, 100)):
    """Display product image with placeholder fallback"""
    try:
        image = load_image_from_url(url)
        if image:
            image.thumbnail(size, Image.Resampling.LANCZOS)
            return image
        else:
            placeholder = Image.new('RGB', size, color='#f0f2f6')
            return placeholder
    except Exception:
        placeholder = Image.new('RGB', size, color='#f0f2f6')
        return placeholder

def show_product_detail(product_data: pd.Series, product_index: int, total_products: int):
    """Display detailed product information with debug logging"""
    debug_log(f"🔍 Showing product detail for index {product_index}")
    
    st.markdown(f'<h1 class="main-header">📦 รายละเอียดสินค้า #{product_index + 1} (DEBUG MODE)</h1>', unsafe_allow_html=True)
    
    # Debug info for this page
    st.markdown('<div class="debug-header">🐛 Debug Info - Product Detail Page</div>', unsafe_allow_html=True)
    debug_session_state()
    
    # Navigation buttons with debug logging
    col1, col2, col3 = st.columns([1, 2, 1])
    with col1:
        if st.button("⬅️ กลับ", type="secondary", key="back_btn"):
            debug_log("🔄 Back button clicked - setting current_page to 'main'")
            st.session_state.current_page = "main"
            debug_log("✅ Session state updated, calling st.rerun()")
            st.rerun()
    
    with col2:
        st.write(f"**สินค้าที่ {product_index + 1} จาก {total_products} รายการ**")
    
    with col3:
        if product_index < total_products - 1:
            if st.button("➡️ สินค้าถัดไป", type="secondary", key="next_btn"):
                debug_log(f"🔄 Next button clicked - changing index from {product_index} to {product_index + 1}")
                st.session_state.selected_product_index = product_index + 1
                debug_log("✅ Session state updated, calling st.rerun()")
                st.rerun()
    
    # Product info display (simplified for debug)
    st.markdown("### 📦 ข้อมูลพื้นฐาน")
    
    if 'product_name' in product_data.index and pd.notna(product_data['product_name']):
        st.write(f"**ชื่อสินค้า:** {product_data['product_name']}")
    
    if 'shop_name' in product_data.index and pd.notna(product_data['shop_name']):
        st.write(f"**ชื่อร้าน:** {product_data['shop_name']}")
    
    if 'price' in product_data.index and pd.notna(product_data['price']):
        st.write(f"**ราคา:** ฿{product_data['price']:,.0f}")
    
    if 'opportunity_score' in product_data.index:
        st.write(f"**คะแนนโอกาส:** {product_data['opportunity_score']:.4f}")

def main():
    """Main application with debug features"""
    st.markdown('<h1 class="main-header">🐛 TikTok Market Analyzer - DEBUG VERSION</h1>', unsafe_allow_html=True)
    
    # Debug header
    st.markdown('<div class="debug-header">🐛 DEBUG MODE ACTIVE - Real-time Navigation Debugging</div>', unsafe_allow_html=True)
    
    # Initialize session state with debug logging
    if 'current_page' not in st.session_state:
        debug_log("🚀 Initializing current_page to 'main'")
        st.session_state.current_page = "main"
    
    if 'selected_product_index' not in st.session_state:
        debug_log("🚀 Initializing selected_product_index to 0")
        st.session_state.selected_product_index = 0
    
    if 'analysis_results' not in st.session_state:
        debug_log("🚀 Initializing analysis_results to None")
        st.session_state.analysis_results = None
    
    if 'button_click_count' not in st.session_state:
        debug_log("🚀 Initializing button_click_count to 0")
        st.session_state.button_click_count = 0
    
    # Debug session state display at the top
    debug_session_state()
    
    debug_log(f"📍 Current page state: {st.session_state.current_page}")
    debug_log(f"📍 Selected product index: {st.session_state.selected_product_index}")
    debug_log(f"📍 Has analysis results: {st.session_state.analysis_results is not None}")
    
    # Page routing with debug logging
    if st.session_state.current_page == "product_detail" and st.session_state.analysis_results is not None:
        debug_log("🔀 Routing to product detail page")
        try:
            scored_df, top_picks, summary, top_n = st.session_state.analysis_results
            product_index = st.session_state.selected_product_index
            
            debug_log(f"📊 Analysis data loaded: {len(top_picks)} products, showing index {product_index}")
            
            if product_index < len(top_picks):
                show_product_detail(top_picks.iloc[product_index], product_index, len(top_picks))
                return
            else:
                debug_log(f"❌ Product index {product_index} out of range (max: {len(top_picks)-1}), returning to main", "ERROR")
                st.session_state.current_page = "main"
                st.error("ไม่พบข้อมูลสินค้าที่เลือก กลับสู่หน้าหลัก")
        except Exception as e:
            debug_log(f"❌ Error in product detail routing: {e}", "ERROR")
            st.session_state.current_page = "main"
            st.error(f"เกิดข้อผิดพลาด: {e}")
    
    # Main page content
    debug_log("🏠 Rendering main page")
    
    # Simple analysis section for debugging
    st.markdown('<h2 class="section-header">🧪 Quick Test Analysis</h2>', unsafe_allow_html=True)
    
    # File selection
    excel_files = get_excel_files()
    if not excel_files:
        st.error("ไม่พบไฟล์ Excel ในโฟลเดอร์ DataInput")
        return
    
    file_options = {f.name: f for f in excel_files}
    selected_file_name = st.selectbox(
        "เลือกไฟล์ Excel:",
        options=list(file_options.keys())
    )
    selected_file = file_options[selected_file_name]
    
    # Quick analyze button
    if st.button("🚀 Quick Analysis (สำหรับ Debug)", type="primary"):
        debug_log("🔬 Starting quick analysis for debugging")
        
        try:
            # Load minimal data
            df = load_and_clean_excel(selected_file, sheet=None)
            debug_log(f"📊 Loaded {len(df)} rows from Excel")
            
            # Quick scoring (just top 5)
            weights = {"gmv": 0.4, "units": 0.3, "competition": 0.2, "saturation": 0.1}
            scored_df = score_market_opportunity(df, weights)
            top_picks = scored_df.sort_values(['opportunity_score'], ascending=False).head(5)
            
            debug_log(f"✅ Quick analysis complete: {len(top_picks)} top products")
            
            # Store results
            st.session_state.analysis_results = (scored_df, top_picks, {}, 5)
            debug_log("💾 Analysis results stored in session state")
            
            st.success("✅ Quick analysis complete! Now test the navigation buttons below.")
            
        except Exception as e:
            debug_log(f"❌ Quick analysis failed: {e}", "ERROR")
            st.error(f"Analysis failed: {e}")
            return
    
    # Debug navigation test section
    if st.session_state.analysis_results is not None:
        st.markdown('<h2 class="section-header">🧪 Navigation Test Section</h2>', unsafe_allow_html=True)
        
        scored_df, top_picks, summary, top_n = st.session_state.analysis_results
        
        st.write(f"**จำนวนสินค้าที่วิเคราะห์แล้ว:** {len(top_picks)} รายการ")
        
        # Create test buttons like the original implementation
        for idx in range(min(3, len(top_picks))):  # Show only first 3 for testing
            product = top_picks.iloc[idx]
            
            st.markdown("---")
            col1, col2 = st.columns([3, 1])
            
            with col1:
                st.write(f"**🏅 อันดับ {idx+1}**")
                if 'product_name' in product.index and pd.notna(product['product_name']):
                    st.write(f"**📦 สินค้า:** {str(product['product_name'])[:100]}")
                if 'opportunity_score' in product.index:
                    st.write(f"**⭐ คะแนนโอกาส:** {product['opportunity_score']:.3f}")
            
            with col2:
                # The critical button - same implementation as the fixed version
                detail_button_key = f"detail_btn_debug_{idx}"
                
                # Debug info before button
                st.markdown(f'<div class="debug-info">🐛 Button key: {detail_button_key}<br/>Target index: {idx}<br/>Current page: {st.session_state.current_page}</div>', unsafe_allow_html=True)
                
                if st.button(f"🔍 ดูรายละเอียด", key=detail_button_key, type="primary"):
                    debug_log(f"🖱️ BUTTON CLICKED! Button: {detail_button_key}, Target index: {idx}")
                    debug_log(f"📍 Before update - current_page: {st.session_state.current_page}, selected_index: {st.session_state.selected_product_index}")
                    
                    # Increment click counter for tracking
                    st.session_state.button_click_count += 1
                    debug_log(f"🔢 Button click count: {st.session_state.button_click_count}")
                    
                    # Update session state - exact same logic as fixed version
                    st.session_state.selected_product_index = idx
                    st.session_state.current_page = "product_detail"
                    
                    debug_log(f"📍 After update - current_page: {st.session_state.current_page}, selected_index: {st.session_state.selected_product_index}")
                    debug_log("🔄 Calling st.rerun()...")
                    
                    # Force a rerun
                    st.rerun()
        
        # Alternative navigation test
        st.markdown('<h3 class="section-header">🔧 Alternative Navigation Test</h3>', unsafe_allow_html=True)
        
        selected_idx = st.selectbox(
            "เลือกสินค้าที่ต้องการดู:",
            options=range(len(top_picks)),
            format_func=lambda x: f"อันดับ {x+1} - {str(top_picks.iloc[x].get('product_name', 'Unknown'))[:50]}"
        )
        
        if st.button("🔍 Go to Detail (Alternative)", key="alt_detail_btn"):
            debug_log(f"🔄 Alternative navigation clicked for index {selected_idx}")
            st.session_state.selected_product_index = selected_idx
            st.session_state.current_page = "product_detail"
            debug_log("✅ Alternative navigation: session state updated, calling rerun")
            st.rerun()
    
    else:
        st.info("👆 กดปุ่ม 'Quick Analysis' เพื่อเริ่มต้นการทดสอบ")

    # Always show debug info at bottom
    st.markdown('<h2 class="section-header">🔍 Real-time Debug Monitor</h2>', unsafe_allow_html=True)
    
    # Button click tracking
    if hasattr(st.session_state, 'button_click_count'):
        st.write(f"**🔢 Total Button Clicks:** {st.session_state.button_click_count}")
    
    # URL parameters debug (if any)
    try:
        query_params = st.query_params
        if query_params:
            st.write("**🔗 URL Parameters:**")
            for key, value in query_params.items():
                st.write(f"- {key}: {value}")
        else:
            st.write("**🔗 URL Parameters:** None")
    except:
        st.write("**🔗 URL Parameters:** Unable to read")

if __name__ == "__main__":
    main()