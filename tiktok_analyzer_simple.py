#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TikTok Market Analyzer - Simple Version
----------------------------------------------------------------------------
ใช้ tabs แทนการนำทางแบบ page เพื่อหลีกเลี่ยงปัญหา session state
"""

import streamlit as st
import pandas as pd
import numpy as np
import json
import time
from pathlib import Path
from typing import List, Optional, Dict
import plotly.express as px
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
    page_title="TikTok Market Analyzer - Simple",
    page_icon="📊",
    layout="wide"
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
    .product-card {
        border: 1px solid #ddd;
        border-radius: 8px;
        padding: 1rem;
        margin: 0.5rem 0;
        background-color: #f9f9f9;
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
def load_image_from_url(url: str, timeout: int = 5):
    """Load image from URL with caching"""
    if pd.isna(url) or not url or not isinstance(url, str):
        return None
    
    try:
        url = url.strip()
        if not url.startswith(('http://', 'https://')):
            return None
            
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
        response = requests.get(url, timeout=timeout, headers=headers)
        response.raise_for_status()
        
        image = Image.open(io.BytesIO(response.content))
        if image.mode in ('RGBA', 'LA', 'P'):
            image = image.convert('RGB')
        return image
        
    except Exception:
        return None

def display_product_image(url: str, size: tuple = (150, 150)):
    """Display product image with fallback"""
    try:
        image = load_image_from_url(url)
        if image:
            image.thumbnail(size, Image.Resampling.LANCZOS)
            return image
        else:
            return Image.new('RGB', size, color='#f0f2f6')
    except Exception:
        return Image.new('RGB', size, color='#f0f2f6')

def show_product_summary(product: pd.Series, rank: int):
    """Show product summary in a card format"""
    with st.container():
        st.markdown('<div class="product-card">', unsafe_allow_html=True)
        
        col1, col2, col3 = st.columns([1, 3, 1])
        
        with col1:
            # Product image
            if pd.notna(product.get('product_image')):
                image = display_product_image(product['product_image'], size=(120, 120))
                if image:
                    st.image(image, width=120)
                else:
                    st.info("🖼️ No image")
            else:
                st.info("🖼️ No image")
        
        with col2:
            # Product details
            st.subheader(f"🏅 อันดับ {rank}")
            
            if pd.notna(product.get('product_name')):
                st.write(f"**📦 สินค้า:** {str(product['product_name'])[:100]}{'...' if len(str(product['product_name'])) > 100 else ''}")
            
            if pd.notna(product.get('shop_name')):
                st.write(f"**🏪 ร้าน:** {product['shop_name']}")
            
            if pd.notna(product.get('price')):
                st.write(f"**💰 ราคา:** ฿{product['price']:,.0f}")
        
        with col3:
            # Metrics
            if pd.notna(product.get('opportunity_score')):
                st.metric("⭐ คะแนนโอกาส", f"{product['opportunity_score']:.3f}")
            
            if pd.notna(product.get('gmv_30d')):
                st.metric("💵 GMV 30วัน", format_number(product['gmv_30d']))
            
            if pd.notna(product.get('units_30d')):
                st.metric("📦 ยอดขาย 30วัน", format_number(product['units_30d']))
        
        st.markdown('</div>', unsafe_allow_html=True)

def show_detailed_product_info(product: pd.Series, rank: int):
    """Show detailed product information"""
    st.header(f"📦 รายละเอียดสินค้าอันดับ {rank}")
    
    # Image and basic info
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.subheader("🖼️ รูปภาพสินค้า")
        if pd.notna(product.get('product_image')):
            image = display_product_image(product['product_image'], size=(300, 300))
            if image:
                st.image(image, width=300)
                
                with st.expander("🔗 URL รูปภาพ"):
                    st.code(product['product_image'])
            else:
                st.error("ไม่สามารถโหลดรูปภาพได้")
        else:
            st.info("ไม่มีรูปภาพ")
    
    with col2:
        st.subheader("📊 ข้อมูลหลัก")
        
        # Key metrics
        metrics_col1, metrics_col2 = st.columns(2)
        with metrics_col1:
            if pd.notna(product.get('opportunity_score')):
                st.metric("⭐ คะแนนโอกาส", f"{product['opportunity_score']:.4f}")
            if pd.notna(product.get('price')):
                st.metric("💰 ราคา", f"฿{product['price']:,.0f}")
        
        with metrics_col2:
            st.metric("🏅 อันดับ", f"#{rank}")
            if pd.notna(product.get('price_sweetspot')):
                st.metric("🎯 ความเหมาะสมราคา", f"{product['price_sweetspot']:.3f}")
    
    # Detailed sections
    st.markdown("---")
    
    # Basic info
    st.subheader("📦 ข้อมูลพื้นฐาน")
    info_col1, info_col2 = st.columns(2)
    
    with info_col1:
        if pd.notna(product.get('product_name')):
            st.write(f"**ชื่อสินค้า:** {product['product_name']}")
        if pd.notna(product.get('shop_name')):
            st.write(f"**ชื่อร้าน:** {product['shop_name']}")
        if pd.notna(product.get('main_category')):
            st.write(f"**หมวดหมู่หลัก:** {product['main_category']}")
    
    with info_col2:
        if pd.notna(product.get('sub_category')):
            st.write(f"**หมวดหมู่ย่อย:** {product['sub_category']}")
        if pd.notna(product.get('commission')):
            st.write(f"**คอมมิชชั่น:** {product['commission']:.2f}%")
    
    # Sales data
    st.subheader("💰 ข้อมูลยอดขายและรายได้")
    sales_col1, sales_col2, sales_col3 = st.columns(3)
    
    with sales_col1:
        st.write("**7 วัน**")
        if pd.notna(product.get('7day_sales')):
            st.write(f"ยอดขาย: {product['7day_sales']:,.0f} ชิ้น")
        if pd.notna(product.get('7day_revenue')):
            st.write(f"รายได้: ฿{product['7day_revenue']:,.0f}")
    
    with sales_col2:
        st.write("**30 วัน (ประมาณ)**")
        if pd.notna(product.get('units_30d')):
            st.write(f"ยอดขาย: {product['units_30d']:,.0f} ชิ้น")
        if pd.notna(product.get('gmv_30d')):
            st.write(f"GMV: ฿{product['gmv_30d']:,.0f}")
    
    with sales_col3:
        st.write("**รวมทั้งหมด**")
        if pd.notna(product.get('total_sales')):
            st.write(f"ยอดขาย: {product['total_sales']:,.0f} ชิ้น")
        if pd.notna(product.get('total_revenue')):
            st.write(f"รายได้: ฿{product['total_revenue']:,.0f}")
    
    # Keywords and hashtags
    st.subheader("🔍 คีย์เวิร์ดและแฮชแท็ก")
    keyword_col1, keyword_col2 = st.columns(2)
    
    with keyword_col1:
        # Find keyword fields
        keyword_fields = [
            ('high_volume_keywords', 'คีย์เวิร์ดปริมาณสูง'),
            ('long_tail_specific_keywords', 'คีย์เวิร์ดแบบ Long-tail'),
            ('tiktok_optimized_keywords', 'คีย์เวิร์ด TikTok'),
            ('keywords', 'คีย์เวิร์ดทั่วไป')
        ]
        
        for field, label in keyword_fields:
            if field in product.index and pd.notna(product[field]):
                st.write(f"**{label}:**")
                keywords = str(product[field]).split(',')
                for keyword in keywords[:8]:
                    if keyword.strip():
                        st.write(f"• {keyword.strip()}")
                if len(keywords) > 8:
                    st.write(f"... และอีก {len(keywords) - 8} คีย์เวิร์ด")
                break
    
    with keyword_col2:
        # Find hashtag fields
        hashtag_fields = ['hashtag', 'hashtags']
        for field in hashtag_fields:
            if field in product.index and pd.notna(product[field]):
                st.write("**แฮชแท็ก:**")
                hashtags = str(product[field]).split(',')
                for hashtag in hashtags[:10]:
                    if hashtag.strip():
                        st.write(f"• #{hashtag.strip()}")
                if len(hashtags) > 10:
                    st.write(f"... และอีก {len(hashtags) - 10} แฮชแท็ก")
                break
    
    # Raw data
    with st.expander("🔍 ข้อมูลดิบทั้งหมด"):
        # Show all non-null fields
        raw_data = []
        for field in product.index:
            if pd.notna(product[field]):
                raw_data.append({"ฟิลด์": field, "ค่า": str(product[field])})
        
        if raw_data:
            st.dataframe(pd.DataFrame(raw_data), use_container_width=True, hide_index=True)

def main():
    st.markdown('<h1 class="main-header">📊 TikTok Market Analyzer - Simple Version</h1>', unsafe_allow_html=True)
    
    # Sidebar - Analysis settings
    with st.sidebar:
        st.header("⚙️ ตั้งค่าการวิเคราะห์")
        
        # File selection
        excel_files = get_excel_files()
        if not excel_files:
            st.error("ไม่พบไฟล์ Excel ในโฟลเดอร์ DataInput")
            st.stop()
        
        file_options = {f.name: f for f in excel_files}
        selected_file_name = st.selectbox("เลือกไฟล์:", options=list(file_options.keys()))
        selected_file = file_options[selected_file_name]
        
        # Other settings
        sheet_name = st.text_input("ชื่อชีท (เว้นว่างใช้ชีทแรก):", value="")
        keywords_input = st.text_area("คีย์เวิร์ดสำหรับกรอง (คั่นด้วยคอมม่า):", value="", height=80)
        
        # Weight settings
        detected_key = detect_category_from_filename(selected_file.stem)
        preset = CATEGORY_PRESETS.get(detected_key, FALLBACK_DEFAULT)
        
        st.subheader("⚖️ น้ำหนักคะแนน")
        w_gmv = st.slider("GMV", 0.0, 1.0, preset["gmv"], 0.05)
        w_units = st.slider("ยอดขาย", 0.0, 1.0, preset["units"], 0.05)
        w_comp = st.slider("การแข่งขัน", 0.0, 1.0, preset["competition"], 0.05)
        w_sat = st.slider("ความอิ่มตัว", 0.0, 1.0, preset["saturation"], 0.05)
        
        top_n = st.number_input("จำนวนสินค้า Top-N:", min_value=1, max_value=50, value=10)
        
        # Analysis button
        if st.button("🚀 เริ่มวิเคราะห์", type="primary"):
            st.session_state.run_analysis = True
    
    # Main content
    if st.session_state.get('run_analysis', False):
        try:
            # Progress
            progress = st.progress(0)
            status = st.empty()
            
            # Load data
            status.text("📂 กำลังโหลดข้อมูล...")
            progress.progress(25)
            df = load_and_clean_excel(selected_file, sheet=sheet_name if sheet_name else None)
            
            # Filter by keywords
            if keywords_input.strip():
                status.text("🔍 กำลังกรองคีย์เวิร์ด...")
                progress.progress(50)
                keywords_list = [k.strip() for k in keywords_input.split(',') if k.strip()]
                df = filter_by_keywords(df, keywords_list)
                
                if len(df) == 0:
                    st.error("❌ ไม่พบข้อมูลที่ตรงกับคีย์เวิร์ดที่ระบุ")
                    st.session_state.run_analysis = False
                    return
            
            # Score calculation
            status.text("📊 กำลังคำนวณคะแนน...")
            progress.progress(75)
            weights = {"gmv": w_gmv, "units": w_units, "competition": w_comp, "saturation": w_sat}
            scored_df = score_market_opportunity(df, weights)
            
            # Get top picks
            sort_cols = [c for c in ["opportunity_score","gmv_30d","units_30d","price_sweetspot"] if c in scored_df.columns]
            top_picks = scored_df.sort_values(sort_cols, ascending=[False]*len(sort_cols)).head(top_n).copy()
            
            progress.progress(100)
            status.text("✅ วิเคราะห์เสร็จสิ้น!")
            time.sleep(1)
            progress.empty()
            status.empty()
            
            # Display results using tabs
            st.success(f"🎉 วิเคราะห์เสร็จแล้ว! พบ {len(scored_df):,} รายการ, แสดง Top {len(top_picks)} รายการ")
            
            # Create tabs for each product
            tab_names = ["📊 สรุปผล"] + [f"📦 อันดับ {i+1}" for i in range(len(top_picks))]
            tabs = st.tabs(tab_names)
            
            # Summary tab
            with tabs[0]:
                st.header("📈 สรุปผลการวิเคราะห์")
                
                # Summary metrics
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("📦 รายการสินค้า", f"{len(scored_df):,}")
                with col2:
                    st.metric("💰 GMV รวม (30วัน)", format_number(scored_df["gmv_30d"].sum()))
                with col3:
                    st.metric("🛒 ยอดขาย (30วัน)", format_number(scored_df["units_30d"].sum()))
                with col4:
                    price_median = scored_df["price"].median() if "price" in scored_df.columns else 0
                    st.metric("💵 ราคาเฉลี่ย", f"฿{price_median:,.0f}" if price_median else "N/A")
                
                st.markdown("---")
                
                # Top products overview
                st.subheader(f"🏆 Top {len(top_picks)} สินค้าที่มีโอกาสสูงสุด")
                
                for i, (_, product) in enumerate(top_picks.iterrows()):
                    show_product_summary(product, i + 1)
                
                # Download section
                st.markdown("---")
                st.subheader("💾 ดาวน์โหลดผลลัพธ์")
                
                col1, col2 = st.columns(2)
                with col1:
                    csv_full = scored_df.to_csv(index=False, encoding='utf-8-sig')
                    st.download_button(
                        "📊 ดาวน์โหลดผลลัพธ์ทั้งหมด (CSV)",
                        csv_full,
                        f"tiktok_analysis_full_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv",
                        "text/csv"
                    )
                
                with col2:
                    csv_top = top_picks.to_csv(index=False, encoding='utf-8-sig')
                    st.download_button(
                        f"🏆 ดาวน์โหลด Top {len(top_picks)} (CSV)",
                        csv_top,
                        f"tiktok_analysis_top{len(top_picks)}_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv",
                        "text/csv"
                    )
            
            # Product detail tabs
            for i, (_, product) in enumerate(top_picks.iterrows()):
                with tabs[i + 1]:
                    show_detailed_product_info(product, i + 1)
                    
        except Exception as e:
            st.error(f"❌ เกิดข้อผิดพลาด: {str(e)}")
            st.session_state.run_analysis = False
    
    else:
        # Welcome screen
        st.info("""
        ## 👋 ยินดีต้อนรับสู่ TikTok Market Analyzer (Simple Version)
        
        ### 🚀 วิธีการใช้งาน:
        1. **เลือกไฟล์ Excel** จาก sidebar ด้านซ้าย
        2. **ตั้งค่าพารามิเตอร์** ตามต้องการ
        3. **กดปุ่ม "เริ่มวิเคราะห์"**
        4. **ใช้ tabs** เพื่อดูผลลัพธ์และรายละเอียดแต่ละสินค้า
        
        ### ✨ คุณสมบัติ:
        - 🧭 **ใช้ Tabs แทนการนำทาง** - ไม่มีปัญหาการเปลี่ยนหน้า
        - 📦 **ดูรายละเอียดสินค้าแต่ละรายการ** - แยกแต่ละ tab
        - 📊 **สรุปผลในแท็บแรก** - ภาพรวมการวิเคราะห์
        - 💾 **ดาวน์โหลดผลลัพธ์** - ทั้งแบบเต็มและ Top-N
        """)

if __name__ == "__main__":
    main()