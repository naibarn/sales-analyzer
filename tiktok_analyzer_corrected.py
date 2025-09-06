#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TikTok Market Analyzer - Corrected Navigation Version
----------------------------------------------------------------------------
- แก้ไขปัญหาการ navigation ที่กลับมาหน้า home
- ใช้ index management ที่ถูกต้อง
- รองรับการ filter keywords
"""

import streamlit as st
import pandas as pd
import numpy as np
import json
import time
from pathlib import Path
from typing import List, Optional, Dict, Tuple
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
    page_title="TikTok Market Analyzer - Corrected",
    page_icon="📊",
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
    .section-header {
        font-size: 1.5rem;
        font-weight: bold;
        color: #4ECDC4;
        margin-top: 2rem;
        margin-bottom: 1rem;
    }
    .stProgress .st-bo {
        background-color: #FF6B6B;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #FF6B6B;
    }
    .debug-note {
        background-color: #e8f4f8;
        border-left: 4px solid #2196F3;
        padding: 10px;
        margin: 10px 0;
        font-size: 0.9em;
    }
</style>
""", unsafe_allow_html=True)

def init_session_state():
    """Initialize all session state variables"""
    if 'page_mode' not in st.session_state:
        st.session_state.page_mode = "main"
    
    if 'selected_product_idx' not in st.session_state:
        st.session_state.selected_product_idx = 0
    
    if 'analysis_data' not in st.session_state:
        st.session_state.analysis_data = None
    
    # Add navigation flag to prevent unwanted resets
    if 'navigation_triggered' not in st.session_state:
        st.session_state.navigation_triggered = False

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

def navigate_to_detail(product_idx: int):
    """Navigate to product detail page"""
    st.session_state.selected_product_idx = product_idx
    st.session_state.page_mode = "detail"
    st.session_state.navigation_triggered = True

def navigate_to_main():
    """Navigate back to main page"""
    st.session_state.page_mode = "main"
    st.session_state.navigation_triggered = True

def create_summary_metrics(summary_data: Dict):
    """Create summary metrics display"""
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            label="📦 รายการสินค้า",
            value=f"{summary_data.get('n_listings', 0):,}"
        )
    
    with col2:
        st.metric(
            label="💰 GMV รวม (30วัน)",
            value=format_number(summary_data.get('gmv_30d_total', 0))
        )
    
    with col3:
        st.metric(
            label="🛒 ยอดขาย (30วัน)",
            value=format_number(summary_data.get('units_30d_total', 0))
        )
    
    with col4:
        price_median = summary_data.get('price_median')
        if price_median:
            st.metric(
                label="💵 ราคาเฉลี่ย",
                value=f"฿{price_median:,.0f}"
            )
        else:
            st.metric(label="💵 ราคาเฉลี่ย", value="N/A")

def show_product_detail_page():
    """Display product detail page"""
    if st.session_state.analysis_data is None:
        st.error("ไม่พบข้อมูลการวิเคราะห์")
        navigate_to_main()
        st.rerun()
        return
    
    # Unpack analysis data
    scored_df, top_picks, summary, top_n = st.session_state.analysis_data
    product_idx = st.session_state.selected_product_idx
    
    # Validate index
    if product_idx >= len(top_picks):
        st.error(f"ไม่พบข้อมูลสินค้าที่ index {product_idx}")
        navigate_to_main()
        st.rerun()
        return
    
    # Get product data - reset index to ensure consistent access
    top_picks_reset = top_picks.reset_index(drop=True)
    product_data = top_picks_reset.iloc[product_idx]
    
    st.markdown(f'<h1 class="main-header">📦 รายละเอียดสินค้า #{product_idx + 1}</h1>', unsafe_allow_html=True)
    
    # Navigation controls
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col1:
        if st.button("⬅️ กลับ", type="secondary", use_container_width=True):
            navigate_to_main()
            st.rerun()
    
    with col2:
        st.write(f"**สินค้าที่ {product_idx + 1} จาก {len(top_picks)} รายการ**")
    
    with col3:
        if product_idx < len(top_picks) - 1:
            if st.button("➡️ ถัดไป", type="secondary", use_container_width=True):
                st.session_state.selected_product_idx = product_idx + 1
                st.rerun()
    
    # Product content
    col_img, col_info = st.columns([1, 2])
    
    with col_img:
        st.markdown("### 🖼️ รูปภาพสินค้า")
        if pd.notna(product_data.get('product_image')):
            with st.spinner("กำลังโหลดรูปภาพ..."):
                image = display_product_image(product_data['product_image'], size=(300, 300))
                if image:
                    st.image(image, width=300)
                else:
                    st.info("ไม่สามารถโหลดรูปภาพได้")
        else:
            st.info("ไม่มีรูปภาพสำหรับสินค้านี้")
    
    with col_info:
        st.markdown("### 📊 ข้อมูลสินค้า")
        
        if 'product_name' in product_data.index and pd.notna(product_data['product_name']):
            st.write("**ชื่อสินค้า:**")
            st.write(product_data['product_name'])
        
        if 'shop_name' in product_data.index and pd.notna(product_data['shop_name']):
            st.write(f"**ร้านค้า:** {product_data['shop_name']}")
        
        metrics_col1, metrics_col2 = st.columns(2)
        
        with metrics_col1:
            if 'opportunity_score' in product_data.index:
                st.metric("⭐ คะแนนโอกาส", f"{product_data['opportunity_score']:.4f}")
            
            if 'price' in product_data.index and pd.notna(product_data['price']):
                st.metric("💰 ราคา", f"฿{product_data['price']:,.0f}")
        
        with metrics_col2:
            if 'gmv_30d' in product_data.index and pd.notna(product_data['gmv_30d']):
                st.metric("💵 GMV (30วัน)", format_number(product_data['gmv_30d']))
            
            if 'units_30d' in product_data.index and pd.notna(product_data['units_30d']):
                st.metric("📦 ยอดขาย (30วัน)", format_number(product_data['units_30d']))
    
    # Sales data section
    st.markdown("---")
    st.markdown("### 💰 ข้อมูลยอดขายและรายได้")
    
    sales_col1, sales_col2, sales_col3 = st.columns(3)
    
    with sales_col1:
        if '7day_sales' in product_data.index and pd.notna(product_data['7day_sales']):
            st.write(f"**ยอดขาย 7 วัน:** {product_data['7day_sales']:,.0f} ชิ้น")
        if '7day_revenue' in product_data.index and pd.notna(product_data['7day_revenue']):
            st.write(f"**รายได้ 7 วัน:** ฿{product_data['7day_revenue']:,.0f}")
    
    with sales_col2:
        if 'units_30d' in product_data.index and pd.notna(product_data['units_30d']):
            st.write(f"**ยอดขาย 30 วัน:** {product_data['units_30d']:,.0f} ชิ้น")
        if 'gmv_30d' in product_data.index and pd.notna(product_data['gmv_30d']):
            st.write(f"**GMV 30 วัน:** ฿{product_data['gmv_30d']:,.0f}")
    
    with sales_col3:
        if 'total_sales' in product_data.index and pd.notna(product_data['total_sales']):
            st.write(f"**ยอดขายรวม:** {product_data['total_sales']:,.0f} ชิ้น")
        if 'total_revenue' in product_data.index and pd.notna(product_data['total_revenue']):
            st.write(f"**รายได้รวม:** ฿{product_data['total_revenue']:,.0f}")

def show_main_page():
    """Display main analysis page"""
    st.markdown('<h1 class="main-header">📊 TikTok Market Analyzer - Corrected</h1>', unsafe_allow_html=True)
    
    # Show Parquet status
    if PARQUET_AVAILABLE:
        st.success("✅ Parquet support พร้อมใช้งาน")
    else:
        st.warning("⚠️ Parquet support ไม่พร้อมใช้งาน")
    
    # Sidebar configuration
    st.sidebar.markdown('<h2 class="section-header">⚙️ ตั้งค่าการวิเคราะห์</h2>', unsafe_allow_html=True)
    
    # File selection
    st.sidebar.subheader("📂 เลือกไฟล์ Excel")
    excel_files = get_excel_files()
    
    if not excel_files:
        st.sidebar.error("ไม่พบไฟล์ Excel ในโฟลเดอร์ DataInput")
        st.error("กรุณาเพิ่มไฟล์ Excel (.xlsx) ในโฟลเดอร์ DataInput")
        return
    
    file_options = {f.name: f for f in excel_files}
    selected_file_name = st.sidebar.selectbox(
        "เลือกไฟล์:",
        options=list(file_options.keys())
    )
    selected_file = file_options[selected_file_name]
    
    # Show file info
    file_size = selected_file.stat().st_size / (1024*1024)
    file_mtime = pd.Timestamp(selected_file.stat().st_mtime, unit='s')
    st.sidebar.info(f"📄 ขนาด: {file_size:.1f}MB\n🕐 แก้ไข: {file_mtime.strftime('%d/%m/%Y %H:%M')}")
    
    # Sheet selection
    sheet_name = st.sidebar.text_input("ชื่อชีท (เว้นว่างใช้ชีทแรก):", value="")
    
    # Keywords filter
    st.sidebar.subheader("🔍 กรองคีย์เวิร์ด")
    keywords_input = st.sidebar.text_area(
        "คีย์เวิร์ดสำหรับกรอง:",
        value="",
        height=100,
        help="ใส่คีย์เวิร์ดคั่นด้วยคอมม่า"
    )
    
    # Detect category
    detected_key = detect_category_from_filename(selected_file.stem)
    preset = CATEGORY_PRESETS.get(detected_key, FALLBACK_DEFAULT)
    
    if detected_key:
        st.sidebar.success(f"🎯 ตรวจจับหมวดหมู่: {detected_key}")
    
    # Weight settings
    st.sidebar.subheader("⚖️ น้ำหนักคะแนน")
    
    col1, col2 = st.sidebar.columns(2)
    with col1:
        w_gmv = st.number_input("GMV", min_value=0.0, max_value=1.0, value=preset["gmv"], step=0.05)
        w_units = st.number_input("ยอดขาย", min_value=0.0, max_value=1.0, value=preset["units"], step=0.05)
    
    with col2:
        w_comp = st.number_input("การแข่งขัน", min_value=0.0, max_value=1.0, value=preset["competition"], step=0.05)
        w_sat = st.number_input("ความอิ่มตัว", min_value=0.0, max_value=1.0, value=preset["saturation"], step=0.05)
    
    # Top N selection
    top_n = st.sidebar.number_input("จำนวนสินค้า Top-N:", min_value=1, max_value=100, value=10, step=1)
    
    # Analysis button
    analyze_button = st.sidebar.button("🚀 เริ่มวิเคราะห์", type="primary", use_container_width=True)
    
    # Main content
    if analyze_button:
        try:
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            # Load data
            status_text.text("📂 กำลังโหลดข้อมูล...")
            progress_bar.progress(20)
            
            df = load_and_clean_excel(selected_file, sheet=sheet_name if sheet_name else None)
            original_count = len(df)
            
            # Filter by keywords
            if keywords_input.strip():
                status_text.text("🔍 กำลังกรองคีย์เวิร์ด...")
                progress_bar.progress(40)
                
                keywords_list = [k.strip() for k in keywords_input.split(',') if k.strip()]
                df = filter_by_keywords(df, keywords_list)
                
                if len(df) == 0:
                    st.error("❌ ไม่พบข้อมูลที่ตรงกับคีย์เวิร์ดที่ระบุ")
                    return
                
                st.info(f"🔍 กรองข้อมูลแล้ว: {original_count:,} → {len(df):,} รายการ")
            
            # Score calculation
            status_text.text("📊 กำลังคำนวณคะแนน...")
            progress_bar.progress(60)
            
            weights = {"gmv": w_gmv, "units": w_units, "competition": w_comp, "saturation": w_sat}
            scored_df = score_market_opportunity(df, weights)
            
            # Prepare results
            status_text.text("📋 กำลังเตรียมผลลัพธ์...")
            progress_bar.progress(80)
            
            # Summary data
            summary = {
                "n_listings": int(scored_df.shape[0]),
                "price_median": float(scored_df["price"].median(skipna=True)) if "price" in scored_df.columns else None,
                "units_30d_total": float(scored_df["units_30d"].sum(skipna=True)),
                "gmv_30d_total": float(scored_df["gmv_30d"].sum(skipna=True)),
            }
            
            # Top picks - IMPORTANT: Reset index for consistent access
            sort_cols = [c for c in ["opportunity_score","gmv_30d","units_30d"] if c in scored_df.columns]
            top_picks = scored_df.sort_values(sort_cols, ascending=[False]*len(sort_cols)).head(top_n).copy()
            top_picks = top_picks.reset_index(drop=True)  # Critical: Reset index
            
            progress_bar.progress(100)
            status_text.text("✅ วิเคราะห์เสร็จสิ้น!")
            
            # Store analysis results
            st.session_state.analysis_data = (scored_df, top_picks, summary, top_n)
            
            time.sleep(1)
            progress_bar.empty()
            status_text.empty()
            
            # Display results
            st.markdown('<h2 class="section-header">📈 ผลลัพธ์การวิเคราะห์</h2>', unsafe_allow_html=True)
            
            # Summary metrics
            create_summary_metrics(summary)
            
            # Top picks display
            st.markdown(f'<h3 class="section-header">🏆 Top {top_n} สินค้าที่มีโอกาสสูงสุด</h3>', unsafe_allow_html=True)
            
            # Product cards with working navigation
            for idx in range(min(top_n, len(top_picks))):
                product = top_picks.iloc[idx]
                
                with st.container():
                    col1, col2, col3 = st.columns([1, 3, 1])
                    
                    with col1:
                        st.metric("🏅 อันดับ", f"#{idx+1}")
                    
                    with col2:
                        if 'product_name' in product.index and pd.notna(product['product_name']):
                            st.write(f"**📦 {str(product['product_name'])[:100]}**")
                        
                        col_info1, col_info2, col_info3 = st.columns(3)
                        
                        with col_info1:
                            if 'opportunity_score' in product.index:
                                st.write(f"⭐ คะแนน: {product['opportunity_score']:.3f}")
                        
                        with col_info2:
                            if 'price' in product.index and pd.notna(product['price']):
                                st.write(f"💰 ราคา: ฿{product['price']:,.0f}")
                        
                        with col_info3:
                            if 'gmv_30d' in product.index and pd.notna(product['gmv_30d']):
                                st.write(f"💵 GMV: {format_number(product['gmv_30d'])}")
                    
                    with col3:
                        # Critical: Use callback function to ensure proper navigation
                        if st.button(
                            "🔍 ดูรายละเอียด",
                            key=f"detail_btn_{idx}",
                            type="primary",
                            use_container_width=True,
                            on_click=navigate_to_detail,
                            args=(idx,)
                        ):
                            st.rerun()
                
                st.markdown("---")
            
            # Download section
            st.markdown('<h3 class="section-header">💾 ดาวน์โหลดผลลัพธ์</h3>', unsafe_allow_html=True)
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                csv_full = scored_df.to_csv(index=False, encoding='utf-8-sig')
                st.download_button(
                    label="📊 ดาวน์โหลดผลลัพธ์ทั้งหมด (CSV)",
                    data=csv_full,
                    file_name=f"tiktok_analysis_full_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    mime="text/csv"
                )
            
            with col2:
                csv_top = top_picks.to_csv(index=False, encoding='utf-8-sig')
                st.download_button(
                    label=f"🏆 ดาวน์โหลด Top {top_n} (CSV)",
                    data=csv_top,
                    file_name=f"tiktok_analysis_top{top_n}_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    mime="text/csv"
                )
            
            with col3:
                summary_json = json.dumps(summary, ensure_ascii=False, indent=2)
                st.download_button(
                    label="📋 ดาวน์โหลดสรุปผล (JSON)",
                    data=summary_json,
                    file_name=f"tiktok_analysis_summary_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.json",
                    mime="application/json"
                )
            
        except Exception as e:
            st.error(f"❌ เกิดข้อผิดพลาดในการวิเคราะห์: {str(e)}")
            st.exception(e)
    
    else:
        # Welcome screen
        st.markdown("""
        ## 👋 ยินดีต้อนรับสู่ TikTok Market Analyzer
        
        ### ✅ เวอร์ชันนี้แก้ไขปัญหา:
        - การ navigation ที่ทำงานไม่ถูกต้อง
        - การจัดการ index เมื่อมีการ filter
        - Session state management ที่เสถียร
        
        ### 🚀 วิธีการใช้งาน:
        1. **เลือกไฟล์ Excel** จากโฟลเดอร์ DataInput
        2. **ตั้งค่าคีย์เวิร์ด** (ถ้าต้องการกรอง)
        3. **ปรับน้ำหนักคะแนน** ตามต้องการ
        4. **กดปุ่ม "เริ่มวิเคราะห์"**
        5. **กดปุ่ม "ดูรายละเอียด"** เพื่อดูข้อมูลเต็ม
        """)
        
        # Show analysis data status
        if st.session_state.analysis_data is not None:
            _, top_picks, _, _ = st.session_state.analysis_data
            st.info(f"📊 มีผลการวิเคราะห์พร้อมแล้ว ({len(top_picks)} รายการ)")
            
            if st.button("📋 ดูผลการวิเคราะห์ล่าสุด", type="secondary"):
                st.rerun()

def main():
    """Main application entry point"""
    # Initialize session state
    init_session_state()
    
    # Check for navigation trigger and reset it
    if st.session_state.navigation_triggered:
        st.session_state.navigation_triggered = False
    
    # Route to appropriate page
    if st.session_state.page_mode == "detail":
        show_product_detail_page()
    else:
        show_main_page()

if __name__ == "__main__":
    main()