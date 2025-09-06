#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TikTok Market Analyzer — Interactive (with Category Presets)
----------------------------------------------------------------------------
- Prompt-driven: ไม่ต้องใส่พารามิเตอร์ตอนรัน
- ตรวจจับ "หมวดหมู่" จากชื่อไฟล์อัตโนมัติ แล้วเติมค่า Weights เริ่มต้นให้เหมาะสม
- ให้ผู้ใช้แก้ไขค่า Weights ได้ (มี default ขึ้นมาให้)
- คิดคะแนนโดย "ไม่ใช้คอมมิชัน" — เน้น GMV + Competition เป็นหลัก

Requirements:
  pip install pandas numpy openpyxl pyarrow

Run:
  python tiktok_market_analyzer_interactive.py
"""

import os
import re
import json
from pathlib import Path
from typing import List, Optional, Dict

import numpy as np
import pandas as pd

# Check for pyarrow availability
try:
    import pyarrow
    PARQUET_AVAILABLE = True
except ImportError:
    PARQUET_AVAILABLE = False
    print("[WARNING] pyarrow ไม่พบ - ไม่สามารถใช้ Parquet ได้ จะใช้ Excel เท่านั้น")
    print("[INFO] ติดตั้ง pyarrow ด้วยคำสั่ง: pip install pyarrow")

# ---------- Utilities ----------

def input_with_default(prompt: str, default: str) -> str:
    s = input(f"{prompt} [{default}]: ").strip()
    return s if s else default

def detect_header_row(df: pd.DataFrame) -> int:
    header_keywords = [
        "product_name", "name", "title", "สินค้า", "ชื่อสินค้า",
        "price", "ราคา",
        "shop_name", "seller", "store_name", "store", "ร้าน", "ผู้ขาย",
        "7day_sales", "7day_revenue", "total_sales", "total_revenue",
        "commission", "คอมมิชัน",
        "relevant_videos", "relevant_influencers", "rank", "image", "product_image",
        "หมวดหมู่หลัก", "หมวดหมู่ย่อย", "main_category", "sub_category",
        "keywords", "hashtags", "คำค้นหา", "แฮชแท็ก"
    ]
    best_idx, best_score = 0, -1
    for i in range(min(30, len(df))):
        row = df.iloc[i].astype(str).str.lower().tolist()
        score = 0
        for cell in row:
            if any(k in cell for k in header_keywords):
                score += 2
            if 0 < len(cell) <= 30:
                score += 1
        if score > best_score:
            best_score, best_idx = score, i
    return best_idx

def standardize_columns(cols: List[str]) -> List[str]:
    out, seen = [], {}
    for c in cols:
        c = ("" if pd.isna(c) else str(c)).strip()
        if c == "" or c.lower() == "nan":
            out.append("")
            continue
        
        # แปลงชื่อไทยที่พบบ่อยเป็นอังกฤษ
        thai_to_eng = {
            "ชื่อสินค้า": "product_name",
            "ราคา": "price",
            "ร้าน": "shop_name",
            "ผู้ขาย": "shop_name",
            "หมวดหมู่หลัก": "main_category",
            "หมวดหมู่ย่อย": "sub_category",
            "คำค้นหา": "keywords",
            "แฮชแท็ก": "hashtags",
            "ยอดขาย_7_วัน": "7day_sales",
            "ยอดขาย_รวม": "total_sales",
            "ยอดรีวิว": "reviews",
            "คะแนน": "rating",
            "คอมมิชชั่น": "commission",
            "รายได้_7_วัน": "7day_revenue",
            "รายได้รวม": "total_revenue",
            "วิดีโอที่เกี่ยวข้อง": "relevant_videos",
            "อินฟลูเอนเซอร์ที่เกี่ยวข้อง": "relevant_influencers"
        }
        
        # ใช้ regex แปลงชื่อคอลัมน์เป็น snake_case
        c = re.sub(r"[\s-]+", "_", c.lower())
        c = re.sub(r"[^\w_]", "", c)
        c = c.strip("_")
        
        # ถ้าเป็นคำไทยที่รู้จัก ให้แปลงเป็นอังกฤษ
        if c in thai_to_eng:
            c = thai_to_eng[c]
        
        i = seen.get(c, 0)
        if i > 0:
            c = f"{c}_{i}"
        seen[c] = i + 1
        out.append(c)
    return out

def extract_keywords_hashtags(df: pd.DataFrame) -> pd.DataFrame:
    """แยกและนับจำนวน keywords และ hashtags"""
    df = df.copy()
    
    # แยก keywords
    if "keywords" in df.columns:
        keywords = df["keywords"].fillna("").str.split(",|;|\s+")
        df["keyword_count"] = keywords.apply(lambda x: len([k for k in x if k]))
    else:
        df["keyword_count"] = 0
        
    # แยก hashtags
    if "hashtags" in df.columns:
        hashtags = df["hashtags"].fillna("").str.split(",|;|\s+")
        df["hashtag_count"] = hashtags.apply(lambda x: len([h for h in x if h]))
    else:
        df["hashtag_count"] = 0
        
    return df

def to_num(x) -> float:
    if pd.isna(x):
        return np.nan
    if isinstance(x, (int, float, np.integer, np.floating)):
        return float(x)
    s = str(x).replace(",", "")
    s = re.sub(r"[^\d\.\-]", "", s)
    try:
        return float(s) if s != "" else np.nan
    except Exception:
        return np.nan

def norm01(s: pd.Series) -> pd.Series:
    s = s.astype(float)
    if s.isna().all():
        return pd.Series(np.nan, index=s.index)
    mx, mn = s.max(skipna=True), s.min(skipna=True)
    if pd.isna(mx) or pd.isna(mn) or mx == mn:
        return pd.Series(0.5, index=s.index)
    return (s - mn) / (mx - mn)

def first_col(df: pd.DataFrame, candidates: List[str]) -> Optional[str]:
    for c in candidates:
        if c in df.columns:
            return c
    return None

# ---------- Category Presets ----------
# คำหลัก (lowercase) ที่จะใช้จับจาก "ชื่อไฟล์" เพื่อ map เป็น preset weights
CATEGORY_PRESETS: Dict[str, Dict[str, float]] = {
    # Apparel
    "kids_fashion":             {"gmv": 0.45, "units": 0.25, "competition": 0.20, "saturation": 0.10},
    "womenswear":               {"gmv": 0.45, "units": 0.25, "competition": 0.20, "saturation": 0.10},
    "menswear":                 {"gmv": 0.45, "units": 0.25, "competition": 0.20, "saturation": 0.10},
    "fashion_accessories":      {"gmv": 0.30, "units": 0.20, "competition": 0.30, "saturation": 0.20},
    "jewellery":                {"gmv": 0.30, "units": 0.20, "competition": 0.30, "saturation": 0.20},
    # Beauty/Health/Food
    "beauty":                   {"gmv": 0.35, "units": 0.25, "competition": 0.25, "saturation": 0.15},
    "personal_care":            {"gmv": 0.35, "units": 0.25, "competition": 0.25, "saturation": 0.15},
    "health":                   {"gmv": 0.40, "units": 0.30, "competition": 0.20, "saturation": 0.10},
    "food":                     {"gmv": 0.40, "units": 0.30, "competition": 0.20, "saturation": 0.10},
    "beverages":                {"gmv": 0.40, "units": 0.30, "competition": 0.20, "saturation": 0.10},
    # Home/Appliances/Tools
    "home_supplies":            {"gmv": 0.50, "units": 0.20, "competition": 0.20, "saturation": 0.10},
    "kitchenware":              {"gmv": 0.50, "units": 0.20, "competition": 0.20, "saturation": 0.10},
    "household_appliances":     {"gmv": 0.50, "units": 0.20, "competition": 0.20, "saturation": 0.10},
    "tools":                    {"gmv": 0.50, "units": 0.20, "competition": 0.20, "saturation": 0.10},
    "hardware":                 {"gmv": 0.50, "units": 0.20, "competition": 0.20, "saturation": 0.10},
    "home_improvement":         {"gmv": 0.50, "units": 0.20, "competition": 0.20, "saturation": 0.10},
    # Electronics
    "phones":                   {"gmv": 0.55, "units": 0.15, "competition": 0.20, "saturation": 0.10},
    "electronics":              {"gmv": 0.55, "units": 0.15, "competition": 0.20, "saturation": 0.10},
    "computers":                {"gmv": 0.55, "units": 0.15, "competition": 0.20, "saturation": 0.10},
    "office_equipment":         {"gmv": 0.55, "units": 0.15, "competition": 0.20, "saturation": 0.10},
    # Parenting & Baby
    "baby":                     {"gmv": 0.40, "units": 0.30, "competition": 0.20, "saturation": 0.10},
    "maternity":                {"gmv": 0.40, "units": 0.30, "competition": 0.20, "saturation": 0.10},
    "pet_supplies":             {"gmv": 0.40, "units": 0.30, "competition": 0.20, "saturation": 0.10},
    # Sports/Outdoor/Toys
    "sports":                   {"gmv": 0.45, "units": 0.25, "competition": 0.20, "saturation": 0.10},
    "outdoor":                  {"gmv": 0.45, "units": 0.25, "competition": 0.20, "saturation": 0.10},
    "toys":                     {"gmv": 0.40, "units": 0.30, "competition": 0.20, "saturation": 0.10},
    # Others
    "luggage":                  {"gmv": 0.45, "units": 0.20, "competition": 0.25, "saturation": 0.10},
    "bags":                     {"gmv": 0.45, "units": 0.20, "competition": 0.25, "saturation": 0.10},
    "books":                    {"gmv": 0.35, "units": 0.25, "competition": 0.25, "saturation": 0.15},
    "magazines":                {"gmv": 0.35, "units": 0.25, "competition": 0.25, "saturation": 0.15},
    "audio":                    {"gmv": 0.45, "units": 0.20, "competition": 0.25, "saturation": 0.10},
    "hobbies":                  {"gmv": 0.40, "units": 0.25, "competition": 0.25, "saturation": 0.10},
    "collectibles":             {"gmv": 0.40, "units": 0.25, "competition": 0.25, "saturation": 0.10},
    "vehicle_supplies":         {"gmv": 0.50, "units": 0.20, "competition": 0.20, "saturation": 0.10},
    "footwear":                 {"gmv": 0.45, "units": 0.25, "competition": 0.20, "saturation": 0.10},
    "shoes":                    {"gmv": 0.45, "units": 0.25, "competition": 0.20, "saturation": 0.10},
    "muslim_fashion":           {"gmv": 0.45, "units": 0.25, "competition": 0.20, "saturation": 0.10},
    "textiles":                 {"gmv": 0.45, "units": 0.25, "competition": 0.20, "saturation": 0.10},
    "soft_furnishings":         {"gmv": 0.45, "units": 0.25, "competition": 0.20, "saturation": 0.10},
    "furniture":                {"gmv": 0.50, "units": 0.20, "competition": 0.20, "saturation": 0.10},
}

FALLBACK_DEFAULT = {"gmv": 0.50, "units": 0.20, "competition": 0.20, "saturation": 0.10}

def detect_category_from_filename(name: str) -> str:
    n = name.lower()
    # replace separators
    n = re.sub(r"[\s\-\._]+", "_", n)
    # try direct keys
    for key in CATEGORY_PRESETS.keys():
        if key in n:
            return key
    # some friendly mappings
    synonyms = {
        "kids": "kids_fashion",
        "kid": "kids_fashion",
        "child": "kids_fashion",
        "children": "kids_fashion",
        "baby_maternity": "baby",
        "personalcare": "personal_care",
        "electronic": "electronics",
        "phone": "phones",
        "appliance": "household_appliances",
        "accessories": "fashion_accessories",
        "jewelry": "jewellery",
        "jewellery_accessories": "jewellery",
        "bag": "bags",
    }
    for k, v in synonyms.items():
        if k in n:
            return v
    return ""

# ---------- Keyword Filtering ----------

def filter_by_keywords(df: pd.DataFrame, keywords: List[str]) -> pd.DataFrame:
    """Filter dataframe based on keyword relevance in specified keyword columns"""
    if not keywords:
        return df
    
    # Convert keywords to lowercase for case-insensitive matching
    keywords_lower = [k.strip().lower() for k in keywords if k.strip()]
    if not keywords_lower:
        return df
    
    # Find keyword columns in the dataframe
    keyword_columns = []
    for col in df.columns:
        col_lower = col.lower()
        if any(kw in col_lower for kw in [
            'high_volume_keywords', 'high-volume_keywords', 'hvol_keywords',
            'long_tail_specific_keywords', 'long-tail_&_specific_keywords', 'longtail_keywords',
            'tiktok_optimized_keywords', 'tiktok-optimized_keywords', 'tiktok_keywords',
            'hashtag', 'hashtags', 'แฮชแท็ก'
        ]):
            keyword_columns.append(col)
    
    if not keyword_columns:
        print(f"[WARNING] No keyword columns found. Available columns: {list(df.columns)}")
        return df
    
    print(f"[INFO] Found keyword columns: {keyword_columns}")
    print(f"[INFO] Filtering by keywords: {keywords_lower}")
    
    # Create a boolean mask for rows that contain any of the specified keywords
    mask = pd.Series([False] * len(df), index=df.index)
    
    for col in keyword_columns:
        col_data = df[col].fillna('').astype(str).str.lower()
        for keyword in keywords_lower:
            # Check if keyword appears in the column data
            mask |= col_data.str.contains(keyword, case=False, na=False)
    
    filtered_df = df[mask].copy()
    
    print(f"[INFO] Original records: {len(df)}, Filtered records: {len(filtered_df)}")
    
    return filtered_df

# ---------- Parquet Conversion & Loading ----------

def get_parquet_path(excel_path: Path) -> Path:
    """Get corresponding Parquet file path for Excel file"""
    return excel_path.parent / f"{excel_path.stem}.parquet"

def should_convert_to_parquet(excel_path: Path, parquet_path: Path) -> bool:
    """Check if Excel file needs to be converted to Parquet"""
    if not PARQUET_AVAILABLE:
        return False
        
    if not parquet_path.exists():
        return True
    
    # Check if Excel file is newer than Parquet file
    excel_mtime = excel_path.stat().st_mtime
    parquet_mtime = parquet_path.stat().st_mtime
    
    return excel_mtime > parquet_mtime

def convert_excel_to_parquet(excel_path: Path, sheet: Optional[str] = None) -> Path:
    """Convert Excel file to Parquet format with data cleaning"""
    if not PARQUET_AVAILABLE:
        raise ImportError("pyarrow is required for Parquet support")
        
    print(f"[INFO] กำลังแปลงไฟล์ Excel เป็น Parquet เพื่อความเร็วในการประมวลผล...")
    
    parquet_path = get_parquet_path(excel_path)
    
    try:
        # Load and clean Excel data
        df = load_and_clean_excel_raw(excel_path, sheet)
        
        # Save as Parquet with compression
        df.to_parquet(parquet_path, index=False, compression='snappy')
        print(f"[OK] แปลงเสร็จสิ้น: {parquet_path}")
        print(f"[INFO] จำนวนรายการ: {len(df):,} แถว, {len(df.columns)} คอลัมน์")
        
        # Show file size comparison
        excel_size = excel_path.stat().st_size / (1024*1024)  # MB
        parquet_size = parquet_path.stat().st_size / (1024*1024)  # MB
        print(f"[INFO] ขนาดไฟล์: Excel {excel_size:.1f}MB → Parquet {parquet_size:.1f}MB (ประหยัด {((excel_size-parquet_size)/excel_size*100):.1f}%)")
        
        return parquet_path
        
    except Exception as e:
        print(f"[ERROR] ไม่สามารถแปลงเป็น Parquet ได้: {e}")
        raise

def load_parquet_data(parquet_path: Path) -> pd.DataFrame:
    """Load data from Parquet file"""
    if not PARQUET_AVAILABLE:
        raise ImportError("pyarrow is required for Parquet support")
        
    print(f"[INFO] กำลังโหลดข้อมูลจากไฟล์ Parquet: {parquet_path.name}")
    
    try:
        import time
        start_time = time.time()
        df = pd.read_parquet(parquet_path)
        load_time = time.time() - start_time
        print(f"[OK] โหลดข้อมูลเสร็จสิ้น: {len(df):,} แถว, {len(df.columns)} คอลัมน์ ใช้เวลา {load_time:.2f} วินาที")
        return df
        
    except Exception as e:
        print(f"[ERROR] ไม่สามารถโหลดไฟล์ Parquet ได้: {e}")
        raise

# ---------- Loading & Cleaning ----------

def load_and_clean_excel_raw(path: Path, sheet: Optional[str] = None) -> pd.DataFrame:
    """Raw Excel loading function - used for conversion to Parquet"""
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    if sheet is None or not sheet:
        xls = pd.ExcelFile(path)
        sheet = xls.sheet_names[0]

    raw = pd.read_excel(path, sheet_name=sheet, header=None)
    hidx = detect_header_row(raw)
    headers = list(raw.iloc[hidx].fillna("").astype(str))
    headers = standardize_columns(headers)
    data = raw.iloc[hidx+1:].copy()
    data.columns = headers
    data = data[[c for c in data.columns if c and c != "nan"]]
    data = data.dropna(how="all").copy()

    # แปลงค่าตัวเลขในคอลัมน์สำคัญ
    numeric_fields = [
        "price", "commission", "7day_sales", "7day_revenue",
        "total_sales", "total_revenue", "relevant_videos",
        "relevant_influencers", "reviews", "rating"
    ]
    for fld in numeric_fields:
        if fld in data.columns:
            data[fld] = data[fld].apply(to_num)

    # ตรวจหาคอลัมน์สำคัญ
    title_col  = first_col(data, ["product_name","name","title","ชื่อสินค้า","สินค้า"])
    price_col  = first_col(data, ["price","ราคา"])
    seller_col = first_col(data, ["shop_name","seller","store_name","store","ร้าน","ผู้ขาย"])
    s7_col     = first_col(data, ["7day_sales","sales_7d"])
    r7_col     = first_col(data, ["7day_revenue","revenue_7d"])
    tsales_col = first_col(data, ["total_sales"])
    trev_col   = first_col(data, ["total_revenue"])
    vids_col   = first_col(data, ["relevant_videos"])
    infl_col   = first_col(data, ["relevant_influencers"])
    main_cat_col = first_col(data, ["main_category","หมวดหมู่หลัก"])
    sub_cat_col = first_col(data, ["sub_category","หมวดหมู่ย่อย"])
    
    # ตรวจหาคอลัมน์คีย์เวิร์ด
    hvol_keywords_col = first_col(data, ["high_volume_keywords", "high-volume_keywords", "hvol_keywords"])
    longtail_keywords_col = first_col(data, ["long_tail_specific_keywords", "long-tail_&_specific_keywords", "longtail_keywords"])
    tiktok_keywords_col = first_col(data, ["tiktok_optimized_keywords", "tiktok-optimized_keywords", "tiktok_keywords"])
    hashtag_col = first_col(data, ["hashtag", "hashtags", "แฮชแท็ก"])

    # คำนวณยอดขายและรายได้ 30 วัน
    if s7_col:
        data["units_30d"] = data[s7_col] * 4.0
    elif tsales_col:
        data["units_30d"] = data[tsales_col]
    else:
        data["units_30d"] = np.nan

    if r7_col:
        data["gmv_30d"] = data[r7_col] * 4.0
    elif price_col and s7_col:
        data["gmv_30d"] = data[price_col] * data[s7_col] * 4.0
    elif trev_col:
        data["gmv_30d"] = data[trev_col]
    else:
        data["gmv_30d"] = np.nan

    # คำนวณส่วนแบ่งร้านค้า
    if seller_col:
        scounts = data[seller_col].fillna("unknown").value_counts(dropna=False)
        data["seller_share_infile"] = data[seller_col].fillna("unknown").map(scounts / scounts.sum())
    else:
        data["seller_share_infile"] = np.nan

    # คำนวณความอิ่มตัวของ content
    sat_cols = [c for c in [vids_col, infl_col] if c]
    if sat_cols:
        data["social_saturation"] = data[sat_cols].sum(axis=1)
    else:
        data["social_saturation"] = np.nan

    # คำนวณความเหมาะสมของราคา
    if price_col:
        medp = data[price_col].replace(0, np.nan).median()
        iqr  = data[price_col].quantile(0.75) - data[price_col].quantile(0.25)
        denom = iqr if (pd.notna(iqr) and iqr > 0) else (medp if (pd.notna(medp) and medp > 0) else 1)
        data["price_sweetspot"] = 1 / (1 + (data[price_col] - medp).abs() / denom)
    else:
        data["price_sweetspot"] = np.nan

    # แปลงชื่อคอลัมน์ให้เป็นมาตรฐาน
    if title_col and "product_name" not in data.columns:
        data["product_name"] = data[title_col]
    if seller_col and "shop_name" not in data.columns:
        data["shop_name"] = data[seller_col]
    if price_col and "price" not in data.columns:
        data["price"] = data[price_col]
    if main_cat_col and "main_category" not in data.columns:
        data["main_category"] = data[main_cat_col]
    if sub_cat_col and "sub_category" not in data.columns:
        data["sub_category"] = data[sub_cat_col]

    # แยก keywords และ hashtags
    data = extract_keywords_hashtags(data)

    return data

def load_and_clean_excel(path: Path, sheet: Optional[str] = None) -> pd.DataFrame:
    """Smart data loader that uses Parquet if available, otherwise loads Excel directly"""
    xlsx_path = Path(path).expanduser().resolve()
    
    if not xlsx_path.exists():
        raise FileNotFoundError(f"File not found: {xlsx_path}")
    
    # If Parquet is not available, load Excel directly
    if not PARQUET_AVAILABLE:
        print(f"[INFO] โหลดข้อมูลจากไฟล์ Excel: {xlsx_path.name}")
        import time
        start_time = time.time()
        df = load_and_clean_excel_raw(xlsx_path, sheet)
        load_time = time.time() - start_time
        print(f"[OK] โหลดข้อมูลเสร็จสิ้น: {len(df):,} แถว, {len(df.columns)} คอลัมน์ ใช้เวลา {load_time:.2f} วินาที")
        return df
    
    # Get corresponding Parquet file path
    parquet_path = get_parquet_path(xlsx_path)
    
    # Check if we need to convert or use existing Parquet
    if should_convert_to_parquet(xlsx_path, parquet_path):
        print(f"[INFO] ตรวจพบไฟล์ Excel: {xlsx_path.name}")
        
        if parquet_path.exists():
            print(f"[INFO] ไฟล์ Excel ใหม่กว่าไฟล์ Parquet - จำเป็นต้องแปลงใหม่")
        else:
            print(f"[INFO] ไม่พบไฟล์ Parquet - จำเป็นต้องแปลง")
        
        # Convert Excel to Parquet
        convert_excel_to_parquet(xlsx_path, sheet)
    else:
        print(f"[INFO] พบไฟล์ Parquet ที่เป็นปัจจุบัน: {parquet_path.name}")
    
    # Load from Parquet
    return load_parquet_data(parquet_path)

# ---------- Scoring ----------

def score_market_opportunity(df: pd.DataFrame, w: Dict[str, float]) -> pd.DataFrame:
    df = df.copy()
    df["score_gmv"]   = norm01(df["gmv_30d"])
    df["score_units"] = norm01(df["units_30d"])
    df["score_competition"] = 1 - norm01(df["seller_share_infile"])
    df["score_saturation"]  = 1 - norm01(df["social_saturation"])

    # normalize weights
    w_gmv = float(w.get("gmv", 0))
    w_units = float(w.get("units", 0))
    w_comp = float(w.get("competition", 0))
    w_sat  = float(w.get("saturation", 0))
    total = w_gmv + w_units + w_comp + w_sat
    if total <= 0:
        w_gmv, w_units, w_comp, w_sat = FALLBACK_DEFAULT.values()
        total = 1.0
    w_gmv, w_units, w_comp, w_sat = [x/total for x in [w_gmv, w_units, w_comp, w_sat]]

    df["opportunity_score"] = (
        df["score_gmv"] * w_gmv +
        df["score_units"] * w_units +
        df["score_competition"] * w_comp +
        df["score_saturation"] * w_sat
    )
    if "price_sweetspot" in df.columns:
        df["opportunity_score"] += 1e-3 * df["price_sweetspot"].fillna(0.5)
    return df

# ---------- Main (Interactive) ----------

def main():
    print("=== TikTok Market Analyzer (Interactive, Category Presets) ===")
    file_path = input_with_default("กรอกพาธไฟล์ Excel ที่ต้องการวิเคราะห์", "./DataInput/your_export.xlsx")
    sheet_name = input_with_default("กรอกชื่อชีท (เว้นว่างเพื่อใช้ชีทแรก)", "")
    keywords_input = input_with_default("กรอกคีย์เวิร์ดสำหรับการกรอง (คั่นด้วยคอมม่า เช่น beauty,skincare,makeup)", "")
    top_n_str = input_with_default("ต้องการคัดมากี่รายการ (Top-N)", "10")

    xlsx_path = Path(file_path).expanduser().resolve()
    detected_key = detect_category_from_filename(xlsx_path.stem)
    preset = CATEGORY_PRESETS.get(detected_key, FALLBACK_DEFAULT)
    print(f"\n[INFO] ตรวจจับหมวดจากชื่อไฟล์: '{detected_key or 'ไม่พบ'}' → preset = {preset}")

    # Default weights (from preset)
    w_gmv_def, w_units_def, w_comp_def, w_sat_def = preset["gmv"], preset["units"], preset["competition"], preset["saturation"]
    print("\n-- ตั้งค่าน้ำหนักคะแนน (กด Enter เพื่อใช้ค่าเริ่มต้น) --")
    w_gmv   = float(input_with_default("น้ำหนัก GMV", str(w_gmv_def)))
    w_units = float(input_with_default("น้ำหนัก Units (ยอดชิ้น)", str(w_units_def)))
    w_comp  = float(input_with_default("น้ำหนัก Competition (โครงสร้างการแข่งขัน)", str(w_comp_def)))
    w_sat   = float(input_with_default("น้ำหนัก Saturation (ความหนาแน่นคอนเทนต์)", str(w_sat_def)))

    # Output dir
    out_dir = xlsx_path.parent / f"{xlsx_path.stem}_analysis"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Load & score
    df = load_and_clean_excel(xlsx_path, sheet=sheet_name if sheet_name else None)
    
    # Filter by keywords if provided
    if keywords_input.strip():
        keywords_list = [k.strip() for k in keywords_input.split(',') if k.strip()]
        print(f"\n[INFO] กำลังกรองข้อมูลด้วยคีย์เวิร์ด: {keywords_list}")
        df = filter_by_keywords(df, keywords_list)
        
        if len(df) == 0:
            print("[ERROR] ไม่พบข้อมูลที่ตรงกับคีย์เวิร์ดที่ระบุ กรุณาตรวจสอบคีย์เวิร์ดและลองใหม่")
            return
    else:
        print("\n[INFO] ไม่ได้ระบุคีย์เวิร์ด จะวิเคราะห์ข้อมูลทั้งหมด")
    
    try:
        top_n = max(1, int(top_n_str))
    except Exception:
        top_n = 10

    weights = {"gmv": w_gmv, "units": w_units, "competition": w_comp, "saturation": w_sat}
    scored = score_market_opportunity(df, weights)

    # Summary
    summary = {
        "n_listings": int(scored.shape[0]),
        "price_median": float(scored["price"].median(skipna=True)) if "price" in scored.columns else None,
        "price_p25": float(scored["price"].quantile(0.25)) if "price" in scored.columns else None,
        "price_p75": float(scored["price"].quantile(0.75)) if "price" in scored.columns else None,
        "units_30d_total": float(scored["units_30d"].sum(skipna=True)),
        "gmv_30d_total": float(scored["gmv_30d"].sum(skipna=True)),
        "weights_used": weights,
        "category_detected": detected_key or "unknown",
        "keywords_filter": keywords_input.strip() if keywords_input.strip() else "none",
        "filtered_keywords": [k.strip() for k in keywords_input.split(',') if k.strip()] if keywords_input.strip() else [],
    }

    # Add category stats
    if "main_category" in scored.columns:
        summary["main_categories"] = scored["main_category"].value_counts().to_dict()
    if "sub_category" in scored.columns:
        summary["sub_categories"] = scored["sub_category"].value_counts().to_dict()

    # Add content stats
    if "keyword_count" in scored.columns:
        summary["avg_keywords"] = float(scored["keyword_count"].mean())
    if "hashtag_count" in scored.columns:
        summary["avg_hashtags"] = float(scored["hashtag_count"].mean())

    # Picks
    sort_cols = [c for c in ["opportunity_score","gmv_30d","units_30d","price_sweetspot"] if c in scored.columns]
    picks = scored.sort_values(sort_cols, ascending=[False]*len(sort_cols)).head(top_n).copy()

    # Save outputs
    scored_out = out_dir / "scored_full.csv"
    picks_out  = out_dir / f"top_{top_n}_picks.csv"
    summary_out = out_dir / "summary.json"
    scored.to_csv(scored_out, index=False)
    picks.to_csv(picks_out, index=False, encoding="utf-8-sig")
    summary_out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[OK] Wrote: {scored_out}")
    print(f"[OK] Wrote: {picks_out}")
    print(f"[OK] Wrote: {summary_out}")

if __name__ == "__main__":
    main()