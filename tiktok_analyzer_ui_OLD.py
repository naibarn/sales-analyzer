#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TikTok Market Analyzer - Web UI
----------------------------------------------------------------------------
- Browser-based interface สำหรับ TikTok Market Analyzer
- เลือกไฟล์ Excel จาก folder DataInput
- ป้อนพารามิเตอร์ผ่าน web form
- แสดงผลลัพธ์และให้ดาวน์โหลดไฟล์

Requirements:
  pip install streamlit pandas numpy openpyxl pyarrow plotly requests Pillow

Run:
  streamlit run tiktok_analyzer_ui.py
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

@st.cache_data(ttl=3600)  # Cache images for 1 hour
def load_image_from_url(url: str, timeout: int = 10):
    """Load image from URL with caching and error handling"""
    if pd.isna(url) or not url or not isinstance(url, str):
        return None
    
    try:
        # Clean URL
        url = url.strip()
        if not url.startswith(('http://', 'https://')):
            return None
            
        # Download image
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        response = requests.get(url, timeout=timeout, headers=headers)
        response.raise_for_status()
        
        # Load image
        image = Image.open(io.BytesIO(response.content))
        
        # Convert to RGB if needed
        if image.mode in ('RGBA', 'LA', 'P'):
            image = image.convert('RGB')
            
        return image
        
    except Exception as e:
        # Return None for any error - will show placeholder
        return None

def display_product_image(url: str, size: tuple = (100, 100)):
    """Display product image with placeholder fallback"""
    try:
        image = load_image_from_url(url)
        if image:
            # Resize image
            image.thumbnail(size, Image.Resampling.LANCZOS)
            return image
        else:
            # Create placeholder image
            placeholder = Image.new('RGB', size, color='#f0f2f6')
            return placeholder
    except Exception:
        # Fallback placeholder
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

def create_visualizations(df: pd.DataFrame):
    """Create data visualizations"""
    if df.empty:
        st.warning("ไม่มีข้อมูลสำหรับแสดงกราफ")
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
                df.head(100),  # Limit to top 100 for performance
                x='units_30d',
                y='gmv_30d',
                size='opportunity_score',
                hover_data=['product_name'] if 'product_name' in df.columns else None,
                title="ความสัมพันธ์ระหว่าง GMV และยอดขาย",
                labels={'units_30d': 'ยอดขาย (30วัน)', 'gmv_30d': 'GMV (30วัน)'}
            )
            fig.update_layout(height=400)
            st.plotly_chart(fig, use_container_width=True)

def show_product_detail(product_data: pd.Series, product_index: int, total_products: int):
    """Display detailed product information"""
    st.markdown(f'<h1 class="main-header">📦 รายละเอียดสินค้า #{product_index + 1}</h1>', unsafe_allow_html=True)
    
    # Navigation buttons
    col1, col2, col3 = st.columns([1, 2, 1])
    with col1:
        if st.button("⬅️ กลับ", type="secondary"):
            st.session_state.current_page = "main"
            try:
                st.rerun()
            except AttributeError:
                st.experimental_rerun()
    
    with col2:
        st.write(f"**สินค้าที่ {product_index + 1} จาก {total_products} รายการ**")
    
    with col3:
        if product_index < total_products - 1:
            if st.button("➡️ สินค้าถัดไป", type="secondary"):
                st.session_state.selected_product_index = product_index + 1
                try:
                    st.rerun()
                except AttributeError:
                    st.experimental_rerun()
    
    # Product image section
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown("### 🖼️ รูปภาพสินค้า")
        if pd.notna(product_data.get('product_image')):
            with st.spinner("กำลังโหลดรูปภาพ..."):
                image = display_product_image(product_data['product_image'], size=(300, 300))
                if image:
                    st.image(image, width=300)
                    
                    # Show original image URL
                    with st.expander("🔗 URL รูปภาพต้นฉบับ"):
                        st.code(product_data['product_image'])
                        if st.button("📋 คัดลอก URL"):
                            st.write("คัดลอกลิงก์ด้านบนเพื่อใช้งาน")
                else:
                    st.error("🖼️ ไม่สามารถโหลดรูปภาพได้")
        else:
            st.info("🖼️ ไม่มีรูปภาพสำหรับสินค้านี้")
    
    with col2:
        st.markdown("### 📊 คะแนนและอันดับ")
        
        # Key metrics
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
            st.write("ไม่มีข้อมูل")
    
    # Content and engagement
    st.markdown("### 🎥 ข้อมูลคอนเทนต์และการมีส่วนร่วม")
    content_col1, content_col2 = st.columns(2)
    
    with content_col1:
        if 'relevant_videos' in product_data.index and pd.notna(product_data['relevant_videos']):
            st.metric("🎬 วิดีโอที่เกี่ยวข้อง", f"{int(product_data['relevant_videos']):,}")
        
        if 'relevant_influencers' in product_data.index and pd.notna(product_data['relevant_influencers']):
            st.metric("👥 อินฟลูเอนเซอร์ที่เกี่ยวข้อง", f"{int(product_data['relevant_influencers']):,}")
    
    with content_col2:
        if 'social_saturation' in product_data.index and pd.notna(product_data['social_saturation']):
            st.metric("📱 ความอิ่มตัวสื่อสังคม", f"{product_data['social_saturation']:,.0f}")
        
        if 'seller_share_infile' in product_data.index and pd.notna(product_data['seller_share_infile']):
            st.metric("🏪 ส่วนแบ่งผู้ขาย", f"{product_data['seller_share_infile']:.1%}")
    
    # Keywords and hashtags
    st.markdown("### 🔍 คีย์เวิร์ดและแฮชแท็ก")
    keyword_col1, keyword_col2 = st.columns(2)
    
    with keyword_col1:
        # Keywords section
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
                for keyword in keywords[:10]:  # Show max 10 keywords
                    if keyword.strip():
                        st.markdown(f"- `{keyword.strip()}`")
                if len(keywords) > 10:
                    st.write(f"... และอีก {len(keywords) - 10} คีย์เวิร์ด")
                break
    
    with keyword_col2:
        # Hashtags section
        hashtag_fields = ['hashtag', 'hashtags']
        for field in hashtag_fields:
            if field in product_data.index and pd.notna(product_data[field]):
                st.write("**แฮชแท็ก:**")
                hashtags = str(product_data[field]).split(',')
                for hashtag in hashtags[:15]:  # Show max 15 hashtags
                    if hashtag.strip():
                        st.markdown(f"- #{hashtag.strip()}")
                if len(hashtags) > 15:
                    st.write(f"... และอีก {len(hashtags) - 15} แฮชแท็ก")
                break
        
        # Keyword/hashtag counts
        if 'keyword_count' in product_data.index and pd.notna(product_data['keyword_count']):
            st.metric("📝 จำนวนคีย์เวิร์ด", f"{int(product_data['keyword_count'])}")
        
        if 'hashtag_count' in product_data.index and pd.notna(product_data['hashtag_count']):
            st.metric("#️⃣ จำนวนแฮชแท็ก", f"{int(product_data['hashtag_count'])}")
    
    # Scoring breakdown
    st.markdown("### 🎯 การให้คะแนนแยกตามหัวข้อ")
    score_col1, score_col2, score_col3, score_col4 = st.columns(4)
    
    with score_col1:
        if 'score_gmv' in product_data.index and pd.notna(product_data['score_gmv']):
            st.metric("💰 คะแนน GMV", f"{product_data['score_gmv']:.3f}")
    
    with score_col2:
        if 'score_units' in product_data.index and pd.notna(product_data['score_units']):
            st.metric("📦 คะแนนยอดขาย", f"{product_data['score_units']:.3f}")
    
    with score_col3:
        if 'score_competition' in product_data.index and pd.notna(product_data['score_competition']):
            st.metric("⚔️ คะแนนการแข่งขัน", f"{product_data['score_competition']:.3f}")
    
    with score_col4:
        if 'score_saturation' in product_data.index and pd.notna(product_data['score_saturation']):
            st.metric("📱 คะแนนความอิ่มตัว", f"{product_data['score_saturation']:.3f}")
    
    # Raw data view
    st.markdown("### 🔍 ข้อมูลดิบทั้งหมด")
    with st.expander("แสดงข้อมูลดิบทั้งหมด (สำหรับผู้เชี่ยวชาญ)"):
        # Convert series to dataframe for better display
        raw_data = pd.DataFrame({
            'Field': product_data.index,
            'Value': product_data.values
        })
        
        # Filter out NaN values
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
    if 'current_page' not in st.session_state:
        st.session_state.current_page = "main"
    if 'selected_product_index' not in st.session_state:
        st.session_state.selected_product_index = 0
    if 'analysis_results' not in st.session_state:
        st.session_state.analysis_results = None
    
    # Alternative method: Use query params for navigation
    try:
        # Check for URL parameters (newer Streamlit versions)
        if hasattr(st, 'query_params'):
            query_params = st.query_params
            if 'page' in query_params and query_params['page'] == 'detail':
                st.session_state.current_page = "product_detail"
                if 'product' in query_params:
                    try:
                        st.session_state.selected_product_index = int(query_params['product'])
                    except (ValueError, TypeError):
                        pass
    except Exception:
        # Fallback for older Streamlit versions
        pass
    
    # Debug information (temporary) - ลบออกหลังจากแก้ไขแล้ว
    with st.sidebar.expander("🔍 Debug Information", expanded=False):
        st.write(f"Current page: {st.session_state.current_page}")
        st.write(f"Analysis results: {st.session_state.analysis_results is not None}")
        if st.session_state.analysis_results:
            st.write(f"Selected product: {st.session_state.selected_product_index}")
        
        # Force navigation buttons for testing
        if st.button("🏠 Force Main", key="force_main"):
            st.session_state.current_page = "main"
            try:
                st.rerun()
            except:
                try:
                    st.experimental_rerun()
                except:
                    st.write("กรุณารีเฟรชหน้าเว็บ")
        
        if st.button("📦 Force Detail", key="force_detail") and st.session_state.analysis_results:
            st.session_state.current_page = "product_detail"
            try:
                st.rerun()
            except:
                try:
                    st.experimental_rerun()
                except:
                    st.write("กรุณารีเฟรชหน้าเว็บ")
    
    # Check if we should show product detail
    if st.session_state.current_page == "product_detail" and st.session_state.analysis_results is not None:
        try:
            scored_df, top_picks, summary, top_n = st.session_state.analysis_results
            product_index = st.session_state.selected_product_index
            
            if product_index < len(top_picks):
                show_product_detail(top_picks.iloc[product_index], product_index, len(top_picks))
                return
            else:
                # Invalid index, go back to main
                st.session_state.current_page = "main"
                st.error("ไม่พบข้อมูลสินค้าที่เลือก กลับสู่หน้าหลัก")
        except Exception as e:
            st.error(f"เกิดข้อผิดพลาดในการแสดงรายละเอียดสินค้า: {e}")
            st.session_state.current_page = "main"
    
    # Main page
    # Header
    st.markdown('<h1 class="main-header">📊 TikTok Market Analyzer</h1>', unsafe_allow_html=True)
    
    # Check Parquet availability
    if PARQUET_AVAILABLE:
        st.success("✅ Parquet support พร้อมใช้งาน - ประมวลผลเร็วขึ้น")
    else:
        st.warning("⚠️ Parquet support ไม่พร้อมใช้งาน - ติดตั้ง pyarrow เพื่อประสิทธิภาพที่ดีขึ้น")
    
    # Sidebar - Input Parameters
    st.sidebar.markdown('<h2 class="section-header">⚙️ ตั้งค่าการวิเคราะห์</h2>', unsafe_allow_html=True)
    
    # File selection
    st.sidebar.subheader("📂 เลือกไฟล์ Excel")
    excel_files = get_excel_files()
    
    if not excel_files:
        st.sidebar.error("ไม่พบไฟล์ Excel ในโฟลเดอร์ DataInput")
        st.error("กรุณาเพิ่มไฟล์ Excel (.xlsx) ในโฟลเดอร์ DataInput")
        st.stop()
    
    file_options = {f.name: f for f in excel_files}
    selected_file_name = st.sidebar.selectbox(
        "เลือกไฟล์:",
        options=list(file_options.keys()),
        help="ไฟล์จะเรียงตามวันที่แก้ไขล่าสุด"
    )
    selected_file = file_options[selected_file_name]
    
    # Show file info
    file_size = selected_file.stat().st_size / (1024*1024)  # MB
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
                    st.stop()
                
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
            
            # Store analysis results in session state for detail view
            st.session_state.analysis_results = (scored_df, top_picks, summary, top_n)
            
            time.sleep(1)
            progress_bar.empty()
            status_text.empty()
            
            # Display results
            st.markdown('<h2 class="section-header">📈 ผลลัพธ์การวิเคราะห์</h2>', unsafe_allow_html=True)
            
            # Summary metrics
            create_summary_metrics(summary)
            
            # Visualizations
            create_visualizations(scored_df)
            
            # Top picks table with images
            st.markdown(f'<h3 class="section-header">🏆 Top {top_n} สินค้าที่มีโอกาสสูงสุด</h3>', unsafe_allow_html=True)
            
            # Check if product_image column exists
            has_images = 'product_image' in top_picks.columns
            
            if has_images and not top_picks['product_image'].isna().all():
                # Display with images in cards format
                st.markdown("### 📸 รายการพร้อมรูปภาพ")
                
                # Create image grid
                cols_per_row = 3
                for i in range(0, len(top_picks), cols_per_row):
                    cols = st.columns(cols_per_row)
                    
                    for j, col in enumerate(cols):
                        idx = i + j
                        if idx < len(top_picks):
                            product = top_picks.iloc[idx]
                            
                            with col:
                                # Display image
                                if pd.notna(product.get('product_image')):
                                    with st.spinner(f"โหลดรูปภาพ {idx+1}..."):
                                        image = display_product_image(
                                            product['product_image'], 
                                            size=(200, 200)
                                        )
                                        if image:
                                            st.image(image, width=200)
                                        else:
                                            st.info("🖼️ ไม่สามารถโหลดรูปภาพได้")
                                else:
                                    st.info("🖼️ ไม่มีรูปภาพ")
                                
                                # Product details card
                                with st.container():
                                    st.markdown("---")
                                    
                                    # Rank and score
                                    st.metric(
                                        label="🏅 อันดับ",
                                        value=f"#{idx+1}"
                                    )
                                    
                                    if 'opportunity_score' in product.index:
                                        st.metric(
                                            label="⭐ คะแนนโอกาส",
                                            value=f"{product['opportunity_score']:.3f}"
                                        )
                                    
                                    # Product name
                                    if 'product_name' in product.index and pd.notna(product['product_name']):
                                        st.write("**📦 สินค้า:**")
                                        st.write(str(product['product_name'])[:100] + "..." if len(str(product['product_name'])) > 100 else str(product['product_name']))
                                    
                                    # Shop name
                                    if 'shop_name' in product.index and pd.notna(product['shop_name']):
                                        st.write(f"**🏪 ร้านค้า:** {product['shop_name']}")
                                    
                                    # Price
                                    if 'price' in product.index and pd.notna(product['price']):
                                        st.write(f"**💰 ราคา:** ฿{product['price']:,.0f}")
                                    
                                    # GMV and Units
                                    col1, col2 = st.columns(2)
                                    with col1:
                                        if 'gmv_30d' in product.index and pd.notna(product['gmv_30d']):
                                            st.write(f"**💵 GMV:** {format_number(product['gmv_30d'])}")
                                    with col2:
                                        if 'units_30d' in product.index and pd.notna(product['units_30d']):
                                            st.write(f"**📦 ยอดขาย:** {format_number(product['units_30d'])}")
                                    
                                    # Image URL (for reference)
                                    if pd.notna(product.get('product_image')):
                                        with st.expander("🔗 URL รูปภาพ"):
                                            st.code(product['product_image'], language=None)
                                    
                                    # View Details button
                                    if st.button(f"🔍 ดูรายละเอียด", key=f"detail_btn_{idx}", type="primary"):
                                        # Store results for detail view
                                        st.session_state.analysis_results = (scored_df, top_picks, summary, top_n)
                                        st.session_state.selected_product_index = idx
                                        st.session_state.current_page = "product_detail"
                                        st.success(f"กำลังเปิดรายละเอียดสินค้าอันดับ {idx + 1}...")
                                        
                                        # Try multiple methods to trigger rerun
                                        rerun_success = False
                                        
                                        # Method 1: st.rerun() (latest)
                                        try:
                                            st.rerun()
                                            rerun_success = True
                                        except AttributeError:
                                            pass
                                        
                                        # Method 2: st.experimental_rerun() (older)
                                        if not rerun_success:
                                            try:
                                                st.experimental_rerun()
                                                rerun_success = True
                                            except AttributeError:
                                                pass
                                        
                                        # Method 3: Query params method
                                        if not rerun_success:
                                            try:
                                                if hasattr(st, 'query_params'):
                                                    st.query_params.page = "detail"
                                                    st.query_params.product = str(idx)
                                                elif hasattr(st, 'experimental_set_query_params'):
                                                    st.experimental_set_query_params(page="detail", product=str(idx))
                                            except Exception:
                                                # Last resort: Show manual instruction
                                                st.info("รีเฟรชหน้าเว็บ (F5) เพื่อดูรายละเอียดสินค้า")
                
                # Also show traditional table
                st.markdown("---")
                st.markdown("### 📊 ตารางข้อมูลแบบเต็ม")
                
            # Prepare display columns for table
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
            
            # Format data for display
            display_df = top_picks[display_cols].copy()
            
            # Format numeric columns
            numeric_cols = ['opportunity_score', 'price', 'gmv_30d', 'units_30d']
            for col in numeric_cols:
                if col in display_df.columns:
                    display_df[col] = display_df[col].round(2)
            
            # Add rank column
            display_df.insert(0, 'อันดับ', range(1, len(display_df) + 1))
            
            st.dataframe(
                display_df,
                use_container_width=True,
                hide_index=True,
                column_config={
                    'อันดับ': st.column_config.NumberColumn(
                        'อันดับ',
                        format="%d"
                    ),
                    'opportunity_score': st.column_config.NumberColumn(
                        'คะแนนโอกาส',
                        format="%.3f"
                    ),
                    'price': st.column_config.NumberColumn(
                        'ราคา (฿)',
                        format="฿%.0f"
                    ),
                    'gmv_30d': st.column_config.NumberColumn(
                        'GMV (30วัน)',
                        format="%.0f"
                    ),
                    'units_30d': st.column_config.NumberColumn(
                        'ยอดขาย (30วัน)',
                        format="%.0f"
                    )
                }
            )
            
            # Quick access to product details
            st.markdown("---")
            st.markdown("### 🔍 เลือกดูรายละเอียดสินค้า")
            
            detail_col1, detail_col2 = st.columns([2, 1])
            with detail_col1:
                selected_rank = st.selectbox(
                    "เลือกอันดับสินค้าที่ต้องการดูรายละเอียด:",
                    options=range(1, len(top_picks) + 1),
                    format_func=lambda x: f"อันดับ {x} - {top_picks.iloc[x-1].get('product_name', 'ไม่มีชื่อ')[:50]}{'...' if len(str(top_picks.iloc[x-1].get('product_name', ''))) > 50 else ''}"
                )
            
            with detail_col2:
                if st.button("🔍 ดูรายละเอียดสินค้า", type="primary", key="detail_from_table"):
                    st.session_state.selected_product_index = selected_rank - 1
                    st.session_state.current_page = "product_detail"
                    st.success(f"กำลังเปิดรายละเอียดสินค้าอันดับ {selected_rank}...")
                    try:
                        st.rerun()
                    except AttributeError:
                        try:
                            st.experimental_rerun()
                        except AttributeError:
                            # Alternative method: Force state change and manual refresh instruction
                            st.info("กดปุ่ม F5 เพื่อรีเฟรชหน้าเว็บ หรือกดปุ่มนี้อีกครั้ง")
                            st.balloons()  # Visual feedback
            
            # Download section
            st.markdown('<h3 class="section-header">💾 ดาวน์โหลดผลลัพธ์</h3>', unsafe_allow_html=True)
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                # Full results CSV
                csv_full = scored_df.to_csv(index=False, encoding='utf-8-sig')
                st.download_button(
                    label="📊 ดาวน์โหลดผลลัพธ์ทั้งหมด (CSV)",
                    data=csv_full,
                    file_name=f"tiktok_analysis_full_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    mime="text/csv"
                )
            
            with col2:
                # Top picks CSV
                csv_top = top_picks.to_csv(index=False, encoding='utf-8-sig')
                st.download_button(
                    label=f"🏆 ดาวน์โหลด Top {top_n} (CSV)",
                    data=csv_top,
                    file_name=f"tiktok_analysis_top{top_n}_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    mime="text/csv"
                )
            
            with col3:
                # Summary JSON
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
        
        ### 🚀 วิธีการใช้งาน:
        1. **เลือกไฟล์ Excel** จากโฟลเดอร์ DataInput ทางซ้าย
        2. **ตั้งค่าคีย์เวิร์ด** (ถ้าต้องการกรองข้อมูล)
        3. **ปรับน้ำหนักคะแนน** ตามต้องการ
        4. **กดปุ่ม "เริ่มวิเคราะห์"** เพื่อเริ่มต้น
        
        ### ✨ คุณสมบัติ:
        - 📊 วิเคราะห์โอกาสทางการตลาดอัตโนมัติ
        - 🔍 กรองข้อมูลด้วยคีย์เวิร์ด
        - 📈 แสดงกราฟและสถิติแบบโต้ตอบ
        - 💾 ดาวน์โหลดผลลัพธ์ในหลายรูปแบบ
        - ⚡ ประมวลผลเร็วด้วย Parquet (ถ้าติดตั้ง pyarrow)
        
        ### 📁 โครงสร้างไฟล์:
        ```
        Sales Analyzer/
        ├── DataInput/          # วางไฟล์ Excel ที่นี่
        │   ├── beauty_data.xlsx
        │   └── electronics_data.xlsx
        ├── tiktok_analyzer_ui.py
        └── tiktok_market_analyzer_interactive.py
        ```
        """)

if __name__ == "__main__":
    main()