#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TikTok Market Analyzer - Fixed Navigation Version
----------------------------------------------------------------------------
- UI เหมือนเวอร์ชัน 2 แต่มีการนำทางที่ทำงานได้จริง
- ใช้วิธีเดียวกับ debug buttons ที่ทำงานได้
"""

import streamlit as st
import streamlit.components.v1 as components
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
    page_title="TikTok Market Analyzer - Fixed",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Remove URL parameter navigation - use session state only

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
    
    # Get all .xlsx files and validate they exist
    excel_files = []
    try:
        for file_path in data_input_path.glob("*.xlsx"):
            # Check if file actually exists and is readable
            if file_path.exists() and file_path.is_file():
                try:
                    # Test if we can get file stats (this will fail for invalid files)
                    file_path.stat()
                    # Check if filename contains only valid characters
                    filename = file_path.name
                    # Skip files with problematic names (starts with special chars that might cause issues)
                    if filename.startswith(('.', '~', '#')) or any(ord(c) > 127 for c in filename):
                        continue
                    excel_files.append(file_path)
                except (OSError, PermissionError, UnicodeError):
                    # Skip files that can't be accessed or have encoding issues
                    continue
    except Exception as e:
        st.error(f"เกิดข้อผิดพลาดในการอ่านโฟลเดอร์: {e}")
        return []
    
    # Sort by modification time, newest first
    try:
        return sorted(excel_files, key=lambda x: x.stat().st_mtime, reverse=True)
    except Exception:
        # If sorting fails, return unsorted list
        return excel_files

def extract_date_from_filename(filename: str) -> str:
    """Extract date from filename format like 'filename_20250823_102024' and format it nicely"""
    import re
    
    # Look for date pattern YYYYMMDD in filename
    date_match = re.search(r'_(\d{8})_', filename)
    if date_match:
        date_str = date_match.group(1)
        try:
            # Parse the date string
            year = date_str[:4]
            month = date_str[4:6]
            day = date_str[6:8]
            
            # Create a readable date format
            date_obj = pd.Timestamp(f"{year}-{month}-{day}")
            return date_obj.strftime("%d/%m/%Y")
        except:
            pass
    
    # If no date pattern found, try to extract any 8-digit number
    date_match = re.search(r'(\d{8})', filename)
    if date_match:
        date_str = date_match.group(1)
        try:
            year = date_str[:4]
            month = date_str[4:6]
            day = date_str[6:8]
            
            date_obj = pd.Timestamp(f"{year}-{month}-{day}")
            return date_obj.strftime("%d/%m/%Y")
        except:
            pass
    
    return "ไม่ระบุวันที่"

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

def show_product_detail(product_data: pd.Series, product_index: int, total_products: int, filename: str = ""):
    """Display detailed product information"""
    
    # Extract and display data date with anchor
    if filename:
        data_date = extract_date_from_filename(filename)
        st.markdown(f'<h1 class="main-header" id="tik-tok-market-analyzer">📦 รายละเอียดสินค้า #{product_index + 1}</h1>', unsafe_allow_html=True)
        st.markdown(f'<div style="text-align: center; color: #666; font-size: 1.1rem; margin-bottom: 1.5rem;">📅 ข้อมูล ณ วันที่ {data_date}</div>', unsafe_allow_html=True)
    else:
        st.markdown(f'<h1 class="main-header" id="tik-tok-market-analyzer">📦 รายละเอียดสินค้า #{product_index + 1}</h1>', unsafe_allow_html=True)
    
    # Navigation buttons
    col1, col2, col3, col4 = st.columns([1, 1, 1, 1])
    with col1:
        if st.button("🏠 Home", type="secondary", key="home_btn"):
            st.session_state.current_page = "main"
            # Add JavaScript to clear URL hash when going back to main page
            st.markdown("""
            <script>
                history.replaceState(null, null, window.location.pathname + window.location.search);
            </script>
            """, unsafe_allow_html=True)
            st.rerun()
    
    with col2:
        if product_index > 0:
            if st.button("⬅️ กลับ", type="secondary", key="back_btn"):
                st.session_state.selected_product_index = product_index - 1
                st.rerun()
    
    with col3:
        st.write(f"**สินค้าที่ {product_index + 1} จาก {total_products} รายการ**")
    
    with col4:
        if product_index < total_products - 1:
            if st.button("➡️ สินค้าถัดไป", type="secondary", key="next_btn"):
                st.session_state.selected_product_index = product_index + 1
                st.rerun()
    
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
    
    # Competition analysis section
    st.markdown("### 🏆 รายละเอียดการแข่งขัน")
    competition_col1, competition_col2, competition_col3 = st.columns(3)
    
    with competition_col1:
        st.write("**👥 ข้อมูลคู่แข่งและวีดีโอ**")
        if 'relevant_influencers' in product_data.index and pd.notna(product_data['relevant_influencers']):
            st.write(f"จำนวนคู่แข่ง: {product_data['relevant_influencers']:,.0f} คน")
        else:
            st.write("จำนวนคู่แข่ง: ไม่มีข้อมูล")
            
        if 'relevant_videos' in product_data.index and pd.notna(product_data['relevant_videos']):
            st.write(f"จำนวนวีดีโอ: {product_data['relevant_videos']:,.0f} วีดีโอ")
        else:
            st.write("จำนวนวีดีโอ: ไม่มีข้อมูล")
    
    with competition_col2:
        st.write("**💰 มูลค่าเฉลี่ยต่อวีดีโอ**")
        
        # Calculate average revenue per video
        if ('total_revenue' in product_data.index and pd.notna(product_data['total_revenue']) and
            'relevant_videos' in product_data.index and pd.notna(product_data['relevant_videos']) and
            product_data['relevant_videos'] > 0):
            avg_revenue_per_video = product_data['total_revenue'] / product_data['relevant_videos']
            st.write(f"มูลค่าเฉลี่ย (รวม): ฿{avg_revenue_per_video:,.0f}")
        else:
            st.write("มูลค่าเฉลี่ย (รวม): ไม่มีข้อมูล")
        
        # Calculate 7-day average revenue per video
        if ('7day_revenue' in product_data.index and pd.notna(product_data['7day_revenue']) and
            'relevant_videos' in product_data.index and pd.notna(product_data['relevant_videos']) and
            product_data['relevant_videos'] > 0):
            avg_7day_revenue_per_video = product_data['7day_revenue'] / product_data['relevant_videos']
            st.write(f"มูลค่าเฉลี่ย (7วัน): ฿{avg_7day_revenue_per_video:,.0f}")
        else:
            st.write("มูลค่าเฉลี่ย (7วัน): ไม่มีข้อมูล")
    
    with competition_col3:
        st.write("**📊 อัตราส่วนการแข่งขัน**")
        
        # Calculate videos per influencer
        if ('relevant_videos' in product_data.index and pd.notna(product_data['relevant_videos']) and
            'relevant_influencers' in product_data.index and pd.notna(product_data['relevant_influencers']) and
            product_data['relevant_influencers'] > 0):
            avg_videos_per_influencer = product_data['relevant_videos'] / product_data['relevant_influencers']
            st.write(f"วีดีโอ/influencer: {avg_videos_per_influencer:.1f}")
        else:
            st.write("วีดีโอ/influencer: ไม่มีข้อมูล")
        
        # Calculate video conversion ratio
        if ('total_revenue' in product_data.index and pd.notna(product_data['total_revenue']) and
            'relevant_videos' in product_data.index and pd.notna(product_data['relevant_videos']) and
            product_data['relevant_videos'] > 0 and product_data['total_revenue'] > 0):
            avg_revenue_per_video = product_data['total_revenue'] / product_data['relevant_videos']
            video_conversion_ratio = avg_revenue_per_video / product_data['total_revenue']
            st.write(f"Conversion Rate: {video_conversion_ratio:.6f}")
        else:
            st.write("Conversion Rate: ไม่มีข้อมูล")
    
    # Keywords and hashtags
    st.markdown("### 🔍 คีย์เวิร์ดและแฮชแท็ก")
    keyword_col1, keyword_col2 = st.columns(2)
    
    with keyword_col1:
        # แสดงคีย์เวิร์ดหลายประเภท - รองรับหลายรูปแบบชื่อ column
        keyword_types = [
            (['high_volume_keywords', 'high-volume_keywords', 'hvol_keywords'], '🔥 คีย์เวิร์ดปริมาณสูง'),
            (['tiktok_optimized_keywords', 'tiktok-optimized_keywords', 'tiktok_keywords'], '📱 คีย์เวิร์ด TikTok'),
            (['keywords'], '💡 คีย์เวิร์ดทั่วไป')
        ]
        
        for field_variants, label in keyword_types:
            # หาชื่อ field ที่มีอยู่จริงในข้อมูล
            found_field = None
            for field in field_variants:
                if field in product_data.index and pd.notna(product_data[field]):
                    found_field = field
                    break
            
            if found_field:
                st.write(f"**{label}:**")
                keywords = str(product_data[found_field]).split(',')
                displayed_keywords = 0
                for keyword in keywords:
                    if keyword.strip() and displayed_keywords < 8:  # จำกัดให้แสดง 8 คีย์เวิร์ดต่อประเภท
                        st.markdown(f"- `{keyword.strip()}`")
                        displayed_keywords += 1
                if len(keywords) > 8:
                    st.write(f"... และอีก {len(keywords) - 8} คีย์เวิร์ด")
                st.write("")  # เว้นบรรทัดระหว่างประเภท
    
    with keyword_col2:
        # แสดงแฮชแท็ก - รองรับหลายรูปแบบชื่อ column
        hashtag_fields = ['hashtag', 'hashtags', 'แฮชแท็ก']
        found_hashtag_field = None
        for field in hashtag_fields:
            if field in product_data.index and pd.notna(product_data[field]):
                found_hashtag_field = field
                break
        
        if found_hashtag_field:
            st.write("**🏷️ แฮชแท็ก:**")
            hashtags = str(product_data[found_hashtag_field]).split(',')
            displayed_hashtags = 0
            for hashtag in hashtags:
                if hashtag.strip() and displayed_hashtags < 12:  # จำกัดให้แสดง 12 แฮชแท็ก
                    clean_hashtag = hashtag.strip()
                    if not clean_hashtag.startswith('#'):
                        clean_hashtag = f"#{clean_hashtag}"
                    st.markdown(f"- `{clean_hashtag}`")
                    displayed_hashtags += 1
            if len(hashtags) > 12:
                st.write(f"... และอีก {len(hashtags) - 12} แฮชแท็ก")
        
        st.write("")  # เว้นบรรทัด
        
        # แสดง Long-tail Keywords แบบไม่แยกบรรทัด
        longtail_fields = ['long_tail__specific_keywords', 'long_tail_specific_keywords', 'long-tail_&_specific_keywords', 'longtail_keywords']
        found_longtail_field = None
        for field in longtail_fields:
            if field in product_data.index and pd.notna(product_data[field]):
                found_longtail_field = field
                break
        
        if found_longtail_field:
            st.write("**🎯 Long-Tail & Specific Keywords:**")
            longtail_keywords = str(product_data[found_longtail_field])
            # แสดงเป็นข้อความต่อเนื่อง ไม่แยกบรรทัด
            st.write(longtail_keywords)
    
    # Raw data view
    st.markdown("### 🔍 ข้อมูลดิบทั้งหมด")
    with st.expander("แสดงข้อมูลดิบทั้งหมด (สำหรับผู้เชี่ยวชาญ)"):
        try:
            # Convert all values to string to avoid PyArrow type conflicts
            raw_data = pd.DataFrame({
                'Field': product_data.index,
                'Value': [str(val) if pd.notna(val) else '' for val in product_data.values]
            })
            
            # Filter out empty values
            raw_data = raw_data[raw_data['Value'] != '']
            
            st.dataframe(
                raw_data,
                use_container_width=True,
                hide_index=True,
                column_config={
                    'Field': 'ชื่อฟิลด์',
                    'Value': 'ค่าข้อมูล'
                }
            )
        except Exception as e:
            st.error(f"ไม่สามารถแสดงข้อมูลดิบได้: {str(e)}")
            st.write("**รายการฟิลด์ที่มีข้อมูล:**")
            for field in product_data.index:
                if pd.notna(product_data[field]):
                    st.write(f"- {field}: {str(product_data[field])[:100]}{'...' if len(str(product_data[field])) > 100 else ''}")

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
            # Create a copy of the data for visualization
            viz_df = df.head(100).copy()
            
            # Clean size data: ensure positive numeric values for size parameter
            size_col = 'opportunity_score'
            if size_col in viz_df.columns:
                # Convert to numeric and handle NaN/invalid values
                viz_df[size_col] = pd.to_numeric(viz_df[size_col], errors='coerce')
                viz_df[size_col] = viz_df[size_col].fillna(0.001)  # Replace NaN with small positive value
                viz_df[size_col] = viz_df[size_col].abs()  # Ensure positive values
                viz_df[size_col] = viz_df[size_col].replace(0, 0.001)  # Replace 0 with small positive value
                
                # Ensure minimum size for visibility
                min_size = viz_df[size_col].min()
                if min_size <= 0:
                    viz_df[size_col] = viz_df[size_col] + 0.001
            else:
                size_col = None
            
            fig = px.scatter(
                viz_df,
                x='units_30d',
                y='gmv_30d',
                size=size_col,
                hover_data=['product_name'] if 'product_name' in viz_df.columns else None,
                title="ความสัมพันธ์ระหว่าง GMV และยอดขาย",
                labels={'units_30d': 'ยอดขาย (30วัน)', 'gmv_30d': 'GMV (30วัน)'}
            )
            fig.update_layout(height=400)
            st.plotly_chart(fig, use_container_width=True)

def main():
    # Initialize session state
    if 'current_page' not in st.session_state:
        st.session_state.current_page = "main"
    if 'selected_product_index' not in st.session_state:
        st.session_state.selected_product_index = 0
    if 'analysis_results' not in st.session_state:
        st.session_state.analysis_results = None
    if 'scroll_to_top' not in st.session_state:
        st.session_state.scroll_to_top = False
    
    # Handle scroll to top if requested
    if st.session_state.scroll_to_top:
        st.session_state.scroll_to_top = False  # Reset flag
        # Use components.html for more reliable JavaScript execution
        components.html("""
        <script>
            // Force immediate scroll using multiple approaches
            function scrollToTop() {
                // Method 1: Direct scroll
                window.parent.scrollTo(0, 0);
                
                // Method 2: Try to find and scroll to target element
                const target = window.parent.document.getElementById('tik-tok-market-analyzer');
                if (target) {
                    target.scrollIntoView();
                } else {
                    // Method 3: Try to find the header by text content
                    const headers = window.parent.document.getElementsByTagName('h1');
                    for (let i = 0; i < headers.length; i++) {
                        if (headers[i].textContent.includes('TikTok Market Analyzer') || 
                            headers[i].textContent.includes('รายละเอียดสินค้า')) {
                            headers[i].scrollIntoView();
                            return;
                        }
                    }
                    // Method 4: Fallback to top
                    window.parent.scrollTo(0, 0);
                }
            }
            
            // Execute immediately and with delays
            scrollToTop();
            setTimeout(scrollToTop, 100);
            setTimeout(scrollToTop, 300);
            setTimeout(scrollToTop, 500);
        </script>
        """, height=0)
    
    # Main page header with anchor
    st.markdown('<h1 class="main-header" id="tik-tok-market-analyzer">📊 TikTok Market Analyzer</h1>', unsafe_allow_html=True)
    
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
    
    # Create display names (readable format) mapped to actual file paths
    file_options = {}
    display_names = []
    
    for f in excel_files:
        # Create readable display name: remove .xlsx extension and replace _ with spaces
        display_name = f.stem.replace('_', ' ')
        file_options[display_name] = f
        display_names.append(display_name)
    
    selected_display_name = st.sidebar.selectbox(
        "เลือกไฟล์:",
        options=display_names,
        help="ไฟล์จะเรียงตามวันที่แก้ไขล่าสุด"
    )
    selected_file = file_options[selected_display_name]
    
    # Check if we should show product detail (after file selection)
    if st.session_state.current_page == "product_detail" and st.session_state.analysis_results is not None:
        try:
            scored_df, top_picks, summary, top_n = st.session_state.analysis_results
            product_index = st.session_state.selected_product_index
            
            if product_index < len(top_picks):
                show_product_detail(top_picks.iloc[product_index], product_index, len(top_picks), selected_file.name)
                return
            else:
                st.session_state.current_page = "main"
                st.error("ไม่พบข้อมูลสินค้าที่เลือก กลับสู่หน้าหลัก")
        except Exception as e:
            st.error(f"เกิดข้อผิดพลาด: {e}")
            st.session_state.current_page = "main"
    
    # Show file info with validation
    try:
        if selected_file.exists() and selected_file.is_file():
            file_size = selected_file.stat().st_size / (1024*1024)
            file_mtime = pd.Timestamp(selected_file.stat().st_mtime, unit='s')
            st.sidebar.info(f"📄 ขนาด: {file_size:.1f}MB\n🕐 แก้ไข: {file_mtime.strftime('%d/%m/%Y %H:%M')}")
        else:
            st.sidebar.error(f"⚠️ ไฟล์ {selected_file.name} ไม่พบในระบบ")
            st.error("ไฟล์ที่เลือกไม่พบในโฟลเดอร์ DataInput กรุณาเลือกไฟล์อื่น")
            st.stop()
    except Exception as e:
        st.sidebar.error(f"⚠️ ไม่สามารถอ่านข้อมูลไฟล์ได้: {e}")
        st.error("เกิดข้อผิดพลาดในการอ่านไฟล์ กรุณาเลือกไฟล์อื่น")
        st.stop()
    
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
    
    # Display data date in main area
    data_date = extract_date_from_filename(selected_file.name)
    st.markdown(f'<div style="text-align: center; color: #666; font-size: 1.2rem; margin-bottom: 1rem;">📅 ข้อมูล ณ วันที่ {data_date}</div>', unsafe_allow_html=True)
    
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
    
    # Main content area - Run analysis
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
            
            # Top picks - CRITICAL: Reset index for consistent access
            sort_cols = [c for c in ["opportunity_score","gmv_30d","units_30d","price_sweetspot"] if c in scored_df.columns]
            top_picks = scored_df.sort_values(sort_cols, ascending=[False]*len(sort_cols)).head(top_n).copy()
            top_picks = top_picks.reset_index(drop=True)  # Critical: Reset index
            
            progress_bar.progress(100)
            status_text.text("✅ วิเคราะห์เสร็จสิ้น!")
            
            # Store analysis results
            st.session_state.analysis_results = (scored_df, top_picks, summary, top_n)
            
            time.sleep(1)
            progress_bar.empty()
            status_text.empty()
            
        except Exception as e:
            st.error(f"❌ เกิดข้อผิดพลาดในการวิเคราะห์: {str(e)}")
            st.exception(e)
    
    # Display results section - Show results if available
    if st.session_state.analysis_results is not None:
        try:
            scored_df, top_picks, summary, stored_top_n = st.session_state.analysis_results
            
            # Display results
            data_date = extract_date_from_filename(selected_file.name)
            st.markdown('<h2 class="section-header">📈 ผลลัพธ์การวิเคราะห์</h2>', unsafe_allow_html=True)
            st.markdown(f'<div style="text-align: center; color: #666; font-size: 1.1rem; margin-bottom: 1rem;">📅 ข้อมูลที่วิเคราะห์ ณ วันที่ {data_date}</div>', unsafe_allow_html=True)
            
            # Summary metrics
            create_summary_metrics(summary)
            
            # Visualizations
            create_visualizations(scored_df)
            
            # Top picks with images
            st.markdown(f'<h3 class="section-header">🏆 Top {stored_top_n} สินค้าที่มีโอกาสสูงสุด</h3>', unsafe_allow_html=True)
            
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
                                
                                # View Details button - moved under image
                                detail_button_key = f"detail_btn_main_{idx}"
                                if st.button(
                                    f"🔍 ดูรายละเอียด", 
                                    key=detail_button_key, 
                                    type="primary",
                                    on_click=lambda idx=idx: [
                                        setattr(st.session_state, 'selected_product_index', idx),
                                        setattr(st.session_state, 'current_page', "product_detail"),
                                        setattr(st.session_state, 'scroll_to_top', True)
                                    ]
                                ):
                                    st.rerun()
                                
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
                    'price': st.column_config.NumberColumn('ราคา (฿)', format="฿%,.0f"),
                    'gmv_30d': st.column_config.NumberColumn('GMV (30วัน)', format="%.0f"),
                    'units_30d': st.column_config.NumberColumn('ยอดขาย (30วัน)', format="%.0f")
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
                    format_func=lambda x: f"อันดับ {x} - {str(top_picks.iloc[x-1].get('product_name', 'ไม่มีชื่อ'))[:50]}{'...' if len(str(top_picks.iloc[x-1].get('product_name', ''))) > 50 else ''}"
                )
            
            with detail_col2:
                if st.button(
                    "🔍 ดูรายละเอียดสินค้า", 
                    type="primary", 
                    key="detail_from_table_main",
                    on_click=lambda: [
                        setattr(st.session_state, 'selected_product_index', selected_rank - 1),
                        setattr(st.session_state, 'current_page', "product_detail"),
                        setattr(st.session_state, 'scroll_to_top', True)
                    ]
                ):
                    st.rerun()
            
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
                    label=f"🏆 ดาวน์โหลด Top {stored_top_n} (CSV)",
                    data=csv_top,
                    file_name=f"tiktok_analysis_top{stored_top_n}_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv",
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
            st.error(f"❌ เกิดข้อผิดพลาดในการแสดงผลลัพธ์: {str(e)}")
            st.session_state.analysis_results = None
            st.exception(e)
    
    elif st.session_state.analysis_results is None:
        # Welcome screen - Only show when no analysis results
        st.markdown("""
        ## 👋 ยินดีต้อนรับสู่ TikTok Market Analyzer
        
        ### 🔧 เวอร์ชันนี้แก้ไขปัญหา:
        - ✅ การกดปุ่ม "ดูรายละเอียด" ทำงานได้ถูกต้อง
        - ✅ ใช้ UI เหมือนเวอร์ชันก่อนหน้า
        - ✅ การนำทางเสถียร ไม่ต้องรีเฟรชหน้าเว็บ
        
        ### 🚀 วิธีการใช้งาน:
        1. **เลือกไฟล์ Excel** จากโฟลเดอร์ DataInput ทางซ้าย
        2. **ตั้งค่าคีย์เวิร์ด** (ถ้าต้องการกรองข้อมูล)
        3. **ปรับน้ำหนักคะแนน** ตามต้องการ
        4. **กดปุ่ม "เริ่มวิเคราะห์"** เพื่อเริ่มต้น
        5. **กดปุ่ม "ดูรายละเอียด"** ในการ์ดสินค้าหรือใช้ dropdown ด้านล่าง
        
        ### ✨ คุณสมบัติ:
        - 📊 วิเคราะห์โอกาสทางการตลาดอัตโนมัติ
        - 🔍 กรองข้อมูลด้วยคีย์เวิร์ด
        - 📈 แสดงกราฟและสถิติแบบโต้ตอบ
        - 📦 ดูรายละเอียดสินค้าแบบครบถ้วน
        - 💾 ดาวน์โหลดผลลัพธ์ในหลายรูปแบบ
        - ⚡ ประมวลผลเร็วด้วย Parquet (ถ้าติดตั้ง pyarrow)
        """)

if __name__ == "__main__":
    main()