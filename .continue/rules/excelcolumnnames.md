---
globs: DataInput/*.xlsx
description: กำหนดมาตรฐานการแปลงชื่อคอลัมน์จากภาษาไทยเป็นภาษาอังกฤษ
---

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

