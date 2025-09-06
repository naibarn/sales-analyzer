#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TikTok Market Analyzer - Web UI (Stable Navigation)
----------------------------------------------------------------------------
- Browser-based interface with stable navigation system
- Uses selectbox instead of buttons to avoid rerun issues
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
    page_title="TikTok Market Analyzer",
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
</style>
""", unsafe_allow_html=True)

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

def show_product_detail(product_data: pd.Series, product_index: int, total_products: int):
    """Display detailed product information"""
    st.markdown(f'<h1 class="main-header">📦 รายละเอียดสินค้า #{product_index + 1}</h1>', unsafe_allow_html=True)
    
    # Navigation info
    st.info(f"กำลังแสดงสินค้าอันดับ {product_index + 1} จาก {total_products} รายการ")
    
    # Product image section
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown("### 🖼️ รูปภาพสินค้า")
        if pd.notna(product_data.get('product_image')):
            with st.spinner("กำลังโหลดรูปภาพ..."):
                image = display_product_image(product_data['product_image'], size=(300, 300))
                if image:
                    st.image(image, width=300)
                    
                    with st.expander("🔗 URL รูปภาพต้นฉบับ"):
                        st.code(product_data['product_image'])
                else:
                    st.error("🖼️ ไม่สามารถโหลดรูปภาพได้")
        else:
            st.info("🖼️ ไม่มีรูปภาพสำหรับสินค้านี้")
    
    with col2:
        st.markdown("### 📊 คะแนนและอันดับ")
        
        metrics_col1, metrics_col2 = st.columns(2)
        with metrics_col1:
            if 'opportunity_score' in product_data.index:
                st.metric("⭐ คะแนนโอกาส", f"{product_data['opportunity_score']:.4f}")
            
            if 'price' in product_data.index and pd.notna(product_data['price']):
                st.metric("💰 ราคา", f"฿{product_data['price']:,.0f}")
        
        with metrics_col2:
            st.metric("🏅 อันดับ", f"#{product_index + 1}")
            
            if 'price_sweetspot' in product_data.index and pd.notna(product_data['price_sweetspot']):
                st.metric("🎯 ความเหมาะสมราคา", f"{product_data['price_sweetspot']:.3f}")
    
    # Detailed information sections
    st.markdown("---")
    
    # Basic product info
    st.markdown("### 📦 ข้อมูลพื้นฐาน")
    basic_info_col1, basic_info_col2 = st.columns(2)
    
    with basic_info_col1:
        if 'product_name' in product_data.index and pd.notna(product_data['product_name']):
            st.write("**ชื่อสินค้า:**")
            st.write(product_data['product_name'])
        
        if 'shop_name' in product_data.index and pd.notna(product_data['shop_name']):
            st.write("**ชื่อร้าน:**")
            st.write(product_data['shop_name'])
            
        if 'main_category' in product_data.index and pd.notna(product_data['main_category']):
            st.write("**หมวดหมู่หลัก:**")
            st.write(product_data['main_category'])
    
    with basic_info_col2:
        if 'sub_category' in product_data.index and pd.notna(product_data['sub_category']):
            st.write("**หมวดหมู่ย่อย:**")
            st.write(product_data['sub_category'])
        
        if 'commission' in product_data.index and pd.notna(product_data['commission']):
            st.write("**คอมมิชชั่น:**")
            st.write(f"{product_data['commission']:.2f}%")
    
    # Sales and revenue data
    st.markdown("### 💰 ข้อมูลยอดขายและรายได้")
    sales_col1, sales_col2, sales_col3 = st.columns(3)
    
    with sales_col1:
        st.write("**📊 ยอดขาย 7 วัน**")
        if '7day_sales' in product_data.index and pd.notna(product_data['7day_sales']):
            st.write(f"{product_data['7day_sales']:,.0f} ชิ้น")
        else:
            st.write("ไม่มีข้อมูล")
            
        st.write("**📊 รายได้ 7 วัน**")
        if '7day_revenue' in product_data.index and pd.notna(product_data['7day_revenue']):
            st.write(f"฿{product_data['7day_revenue']:,.0f}")
        else:
            st.write("ไม่มีข้อมูล")
    
    with sales_col2:
        st.write("**📈 ยอดขาย 30 วัน (ประมาณ)**")
        if 'units_30d' in product_data.index and pd.notna(product_data['units_30d']):
            st.write(f"{product_data['units_30d']:,.0f} ชิ้น")
        else:
            st.write("ไม่มีข้อมูล")
            
        st.write("**📈 GMV 30 วัน (ประมาณ)**")
        if 'gmv_30d' in product_data.index and pd.notna(product_data['gmv_30d']):
            st.write(f"฿{product_data['gmv_30d']:,.0f}")
        else:
            st.write("ไม่มีข้อมูล")
    
    with sales_col3:
        st.write("**📊 ยอดขายรวม**")
        if 'total_sales' in product_data.index and pd.notna(product_data['total_sales']):
            st.write(f"{product_data['total_sales']:,.0f} ชิ้น")
        else:
            st.write("ไม่มีข้อมูล")
            
        st.write("**📊 รายได้รวม**")
        if 'total_revenue' in product_data.index and pd.notna(product_data['total_revenue']):
            st.write(f"฿{product_data['total_revenue']:,.0f}")
        else:
            st.write("ไม่มีข้อมูล")
    
    # Keywords and hashtags
    st.markdown("### 🔍 คีย์เวิร์ดและแฮชแท็ก")
    keyword_col1, keyword_col2 = st.columns(2)
    
    with keyword_col1:
        keyword_fields = [
            ('high_volume_keywords', 'คีย์เวิร์ดปริมาณสูง'),
            ('long_tail_specific_keywords', 'คีย์เวิร์ดแบบ Long-tail'),
            ('tiktok_optimized_keywords', 'คีย์เวิร์ด TikTok'),
            ('keywords', 'คีย์เวิร์ดทั่วไป')
        ]
        
        for field, label in keyword_fields:
            if field in product_data.index and pd.notna(product_data[field]):
                st.write(f"**{label}:**")
                keywords = str(product_data[field]).split(',')
                for keyword in keywords[:10]:
                    if keyword.strip():
                        st.markdown(f"- `{keyword.strip()}`")
                if len(keywords) > 10:
                    st.write(f"... และอีก {len(keywords) - 10} คีย์เวิร์ด")
                break
    
    with keyword_col2:
        hashtag_fields = ['hashtag', 'hashtags']
        for field in hashtag_fields:
            if field in product_data.index and pd.notna(product_data[field]):
                st.write("**แฮชแท็ก:**")
                hashtags = str(product_data[field]).split(',')
                for hashtag in hashtags[:15]:
                    if hashtag.strip():
                        st.markdown(f"- #{hashtag.strip()}")
                if len(hashtags) > 15:
                    st.write(f"... และอีก {len(hashtags) - 15} แฮชแท็ก")
                break
    
    # Raw data view
    st.markdown("### 🔍 ข้อมูลดิบทั้งหมด")
    with st.expander("แสดงข้อมูลดิบทั้งหมด (สำหรับผู้เชี่ยวชาญ)"):
        raw_data = pd.DataFrame({
            'Field': product_data.index,
            'Value': product_data.values
        })
        
        raw_data = raw_data[raw_data['Value'].notna()]
        
        st.dataframe(
            raw_data,
            use_container_width=True,
            hide_index=True,
            column_config={
                'Field': 'ชื่อฟิลด์',
                'Value': 'ค่าข้อมูล'
            }
        )

def main():
    # Initialize session state
    if 'analysis_results' not in st.session_state:
        st.session_state.analysis_results = None
    
    st.markdown('<h1 class="main-header">📊 TikTok Market Analyzer</h1>', unsafe_allow_html=True)
    
    # Check Parquet availability
    if PARQUET_AVAILABLE:
        st.success("✅ Parquet support พร้อมใช้งาน - ประมวลผลเร็วขึ้น")
    else:
        st.warning("⚠️ Parquet support ไม่พร้อมใช้งาน - ติดตั้ง pyarrow เพื่อประสิทธิภาพที่ดีขึ้น")
    
    # Navigation selector in sidebar
    st.sidebar.markdown('<h2 class="section-header">🧭 การนำทาง</h2>', unsafe_allow_html=True)
    
    # Show navigation only if analysis results are available
    if st.session_state.analysis_results is not None:
        scored_df, top_picks, summary, top_n = st.session_state.analysis_results
        
        view_options = ["📊 หน้าผลลัพธ์"] + [
            f"📦 สินค้าอันดับ {i+1}: {str(top_picks.iloc[i].get('product_name', 'ไม่มีชื่อ'))[:30]}{'...' if len(str(top_picks.iloc[i].get('product_name', ''))) > 30 else ''}"
            for i in range(len(top_picks))
        ]
        
        selected_view = st.sidebar.selectbox(
            "เลือกหน้าที่ต้องการดู:",
            options=view_options,
            index=0
        )
        
        # Show appropriate page based on selection
        if selected_view == "📊 หน้าผลลัพธ์":
            show_main_results(scored_df, top_picks, summary, top_n)
        else:
            # Extract product index from selection
            product_index = view_options.index(selected_view) - 1
            show_product_detail(top_picks.iloc[product_index], product_index, len(top_picks))
            
            # Back to results button
            if st.sidebar.button("⬅️ กลับไปหน้าผลลัพธ์"):
                st.sidebar.success("เลือก '📊 หน้าผลลัพธ์' ข้างบนเพื่อกลับ")
    else:
        show_analysis_form()

def show_main_results(scored_df, top_picks, summary, top_n):
    """Show main results page"""
    # Display results
    st.markdown('<h2 class="section-header">📈 ผลลัพธ์การวิเคราะห์</h2>', unsafe_allow_html=True)
    
    # Summary metrics
    create_summary_metrics(summary)
    
    # Create visualizations
    create_visualizations(scored_df)
    
    # Top picks with images
    st.markdown(f'<h3 class="section-header">🏆 Top {top_n} สินค้าที่มีโอกาสสูงสุด</h3>', unsafe_allow_html=True)
    
    has_images = 'product_image' in top_picks.columns
    
    if has_images and not top_picks['product_image'].isna().all():
        st.markdown("### 📸 รายการพร้อมรูปภาพ")
        
        cols_per_row = 3
        for i in range(0, len(top_picks), cols_per_row):
            cols = st.columns(cols_per_row)
            
            for j, col in enumerate(cols):
                idx = i + j
                if idx < len(top_picks):
                    product = top_picks.iloc[idx]
                    
                    with col:
                        if pd.notna(product.get('product_image')):
                            with st.spinner(f"โหลดรูปภาพ {idx+1}..."):
                                image = display_product_image(product['product_image'], size=(200, 200))
                                if image:
                                    st.image(image, width=200)
                                else:
                                    st.info("🖼️ ไม่สามารถโหลดรูปภาพได้")
                        else:
                            st.info("🖼️ ไม่มีรูปภาพ")
                        
                        with st.container():
                            st.markdown("---")
                            
                            st.metric(label="🏅 อันดับ", value=f"#{idx+1}")
                            
                            if 'opportunity_score' in product.index:
                                st.metric(label="⭐ คะแนนโอกาส", value=f"{product['opportunity_score']:.3f}")
                            
                            if 'product_name' in product.index and pd.notna(product['product_name']):
                                st.write("**📦 สินค้า:**")
                                st.write(str(product['product_name'])[:100] + "..." if len(str(product['product_name'])) > 100 else str(product['product_name']))
                            
                            if 'shop_name' in product.index and pd.notna(product['shop_name']):
                                st.write(f"**🏪 ร้านค้า:** {product['shop_name']}")
                            
                            if 'price' in product.index and pd.notna(product['price']):
                                st.write(f"**💰 ราคา:** ฿{product['price']:,.0f}")
                            
                            col1, col2 = st.columns(2)
                            with col1:
                                if 'gmv_30d' in product.index and pd.notna(product['gmv_30d']):
                                    st.write(f"**💵 GMV:** {format_number(product['gmv_30d'])}")
                            with col2:
                                if 'units_30d' in product.index and pd.notna(product['units_30d']):
                                    st.write(f"**📦 ยอดขาย:** {format_number(product['units_30d'])}")
                            
                            st.info(f"💡 เลือก 'สินค้าอันดับ {idx+1}' จาก sidebar เพื่อดูรายละเอียด")
        
        st.markdown("---")
    
    # Results table
    st.markdown("### 📊 ตารางข้อมูลแบบเต็ม")
    
    display_cols = ['opportunity_score']
    if 'product_name' in top_picks.columns:
        display_cols.insert(0, 'product_name')
    if 'shop_name' in top_picks.columns:
        display_cols.append('shop_name')
    if 'price' in top_picks.columns:
        display_cols.append('price')
    if 'gmv_30d' in top_picks.columns:
        display_cols.append('gmv_30d')
    if 'units_30d' in top_picks.columns:
        display_cols.append('units_30d')
    
    display_df = top_picks[display_cols].copy()
    
    numeric_cols = ['opportunity_score', 'price', 'gmv_30d', 'units_30d']
    for col in numeric_cols:
        if col in display_df.columns:
            display_df[col] = display_df[col].round(2)
    
    display_df.insert(0, 'อันดับ', range(1, len(display_df) + 1))
    
    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            'อันดับ': st.column_config.NumberColumn('อันดับ', format="%d"),
            'opportunity_score': st.column_config.NumberColumn('คะแนนโอกาส', format="%.3f"),
            'price': st.column_config.NumberColumn('ราคา (฿)', format="฿%.0f"),
            'gmv_30d': st.column_config.NumberColumn('GMV (30วัน)', format="%.0f"),
            'units_30d': st.column_config.NumberColumn('ยอดขาย (30วัน)', format="%.0f")
        }
    )
    
    # Download section
    show_download_section(scored_df, top_picks, summary)

def create_visualizations(df: pd.DataFrame):
    """Create data visualizations"""
    if df.empty:
        st.warning("ไม่มีข้อมูลสำหรับแสดงกราฟ")
        return
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📊 Top 10 สินค้าโอกาสสูงสุด")
        top_products = df.nlargest(10, 'opportunity_score')
        
        if not top_products.empty and 'product_name' in top_products.columns:
            fig = px.bar(
                top_products,
                x='opportunity_score',
                y='product_name',
                orientation='h',
                title="คะแนนโอกาสทางการตลาด",
                labels={'opportunity_score': 'คะแนนโอกาส', 'product_name': 'ชื่อสินค้า'}
            )
            fig.update_layout(height=400, yaxis={'categoryorder': 'total ascending'})
            st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        st.subheader("💰 GMV vs ยอดขาย")
        if 'gmv_30d' in df.columns and 'units_30d' in df.columns:
            fig = px.scatter(
                df.head(100),
                x='units_30d',
                y='gmv_30d',
                size='opportunity_score',
                hover_data=['product_name'] if 'product_name' in df.columns else None,
                title="ความสัมพันธ์ระหว่าง GMV และยอดขาย",
                labels={'units_30d': 'ยอดขาย (30วัน)', 'gmv_30d': 'GMV (30วัน)'}
            )
            fig.update_layout(height=400)
            st.plotly_chart(fig, use_container_width=True)

def show_download_section(scored_df, top_picks, summary):
    """Show download section"""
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
            label=f"🏆 ดาวน์โหลด Top {len(top_picks)} (CSV)",
            data=csv_top,
            file_name=f"tiktok_analysis_top{len(top_picks)}_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv",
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

def show_analysis_form():
    """Show analysis input form"""
    # Sidebar - Input Parameters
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
        options=list(file_options.keys()),
        help="ไฟล์จะเรียงตามวันที่แก้ไขล่าสุด"
    )
    selected_file = file_options[selected_file_name]
    
    # Show file info
    file_size = selected_file.stat().st_size / (1024*1024)
    file_mtime = pd.Timestamp(selected_file.stat().st_mtime, unit='s')
    st.sidebar.info(f"📄 ขนาด: {file_size:.1f}MB\n🕐 แก้ไข: {file_mtime.strftime('%d/%m/%Y %H:%M')}")
    
    # Sheet selection
    sheet_name = st.sidebar.text_input(
        "ชื่อชีท (เว้นว่างใช้ชีทแรก):",
        value="",
        help="ระบุชื่อชีทที่ต้องการ หรือเว้นว่างเพื่อใช้ชีทแรก"
    )
    
    # Keywords filter
    st.sidebar.subheader("🔍 กรองคีย์เวิร์ด")
    keywords_input = st.sidebar.text_area(
        "คีย์เวิร์ดสำหรับกรอง:",
        value="",
        height=100,
        help="ใส่คีย์เวิร์ดคั่นด้วยคอมม่า เช่น beauty,skincare,makeup\nเว้นว่างเพื่อวิเคราะห์ข้อมูลทั้งหมด"
    )
    
    # Detect category and show preset
    detected_key = detect_category_from_filename(selected_file.stem)
    preset = CATEGORY_PRESETS.get(detected_key, FALLBACK_DEFAULT)
    
    if detected_key:
        st.sidebar.success(f"🎯 ตรวจจับหมวดหมู่: {detected_key}")
    else:
        st.sidebar.info("🎯 ใช้ค่าเริ่มต้น")
    
    # Weight settings
    st.sidebar.subheader("⚖️ น้ำหนักคะแนน")
    
    col1, col2 = st.sidebar.columns(2)
    with col1:
        w_gmv = st.number_input("GMV", min_value=0.0, max_value=1.0, value=preset["gmv"], step=0.05)
        w_units = st.number_input("ยอดขาย", min_value=0.0, max_value=1.0, value=preset["units"], step=0.05)
    
    with col2:
        w_comp = st.number_input("การแข่งขัน", min_value=0.0, max_value=1.0, value=preset["competition"], step=0.05)
        w_sat = st.number_input("ความอิ่มตัว", min_value=0.0, max_value=1.0, value=preset["saturation"], step=0.05)
    
    # Normalize weights
    total_weight = w_gmv + w_units + w_comp + w_sat
    if total_weight > 0:
        w_gmv_norm = w_gmv / total_weight
        w_units_norm = w_units / total_weight
        w_comp_norm = w_comp / total_weight
        w_sat_norm = w_sat / total_weight
        st.sidebar.info(f"น้ำหนักปรับ: GMV:{w_gmv_norm:.2f}, ยอด:{w_units_norm:.2f}, แข่ง:{w_comp_norm:.2f}, อิ่ม:{w_sat_norm:.2f}")
    
    # Top N selection
    top_n = st.sidebar.number_input(
        "จำนวนสินค้า Top-N:",
        min_value=1,
        max_value=100,
        value=10,
        step=1
    )
    
    # Analysis button
    analyze_button = st.sidebar.button("🚀 เริ่มวิเคราะห์", type="primary")
    
    # Main content area
    if analyze_button:
        try:
            # Progress tracking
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
                "price_p25": float(scored_df["price"].quantile(0.25)) if "price" in scored_df.columns else None,
                "price_p75": float(scored_df["price"].quantile(0.75)) if "price" in scored_df.columns else None,
                "units_30d_total": float(scored_df["units_30d"].sum(skipna=True)),
                "gmv_30d_total": float(scored_df["gmv_30d"].sum(skipna=True)),
                "weights_used": weights,
                "category_detected": detected_key or "unknown",
                "keywords_filter": keywords_input.strip() if keywords_input.strip() else "none",
            }
            
            # Top picks
            sort_cols = [c for c in ["opportunity_score","gmv_30d","units_30d","price_sweetspot"] if c in scored_df.columns]
            top_picks = scored_df.sort_values(sort_cols, ascending=[False]*len(sort_cols)).head(top_n).copy()
            
            progress_bar.progress(100)
            status_text.text("✅ วิเคราะห์เสร็จสิ้น!")
            
            # Store analysis results
            st.session_state.analysis_results = (scored_df, top_picks, summary, top_n)
            
            time.sleep(1)
            progress_bar.empty()
            status_text.empty()
            
            st.success("🎉 การวิเคราะห์เสร็จสมบูรณ์! ใช้ sidebar ด้านซ้ายเพื่อดูผลลัพธ์และรายละเอียดสินค้า")
            
        except Exception as e:
            st.error(f"❌ เกิดข้อผิดพลาดในการวิเคราะห์: {str(e)}")
            st.exception(e)
    
    else:
        # Welcome screen
        st.markdown("""
        ## 👋 ยินดีต้อนรับสู่ TikTok Market Analyzer (Stable Version)
        
        ### 🚀 วิธีการใช้งาน:
        1. **เลือกไฟล์ Excel** จากโฟลเดอร์ DataInput ทางซ้าย
        2. **ตั้งค่าคีย์เวิร์ด** (ถ้าต้องการกรองข้อมูล)
        3. **ปรับน้ำหนักคะแนน** ตามต้องการ
        4. **กดปุ่ม "เริ่มวิเคราะห์"** เพื่อเริ่มต้น
        5. **ใช้ sidebar เพื่อเลือกดู** ผลลัพธ์หรือรายละเอียดสินค้า
        
        ### ✨ คุณสมบัติใหม่:
        - 🧭 **การนำทางที่เสถียร**: ใช้ selectbox แทนปุ่มเพื่อหลีกเลี่ยงปัญหา rerun
        - 📦 **ดูรายละเอียดสินค้า**: เลือกจาก dropdown ใน sidebar
        - 🔄 **ไม่ต้องรีเฟรช**: เปลี่ยนหน้าได้โดยไม่ต้องรีเฟรชเบราว์เซอร์
        
        ### 📁 โครงสร้างไฟล์:
        ```
        Sales Analyzer/
        ├── DataInput/          # วางไฟล์ Excel ที่นี่
        │   ├── beauty_data.xlsx
        │   └── electronics_data.xlsx
        ├── tiktok_analyzer_ui_stable.py  # ไฟล์นี้ (เวอร์ชันเสถียร)
        └── tiktok_market_analyzer_interactive.py
        ```
        """)

if __name__ == "__main__":
    main()