# TikTok Market Analyzer - Web UI

เครื่องมือวิเคราะห์โอกาสทางการตลาดใน TikTok พร้อม Web Interface ที่ใช้งานง่าย

## 🚀 การติดตั้ง

### 1. ติดตั้ง Dependencies
```bash
pip install -r requirements.txt
```

### 2. เตรียม Data Folder
สร้างโฟลเดอร์ `DataInput` และวางไฟล์ Excel (.xlsx) ที่ต้องการวิเคราะห์

```
Sales Analyzer/
├── DataInput/
│   ├── beauty_products.xlsx
│   ├── electronics_data.xlsx
│   └── fashion_items.xlsx
├── tiktok_analyzer_ui.py
└── requirements.txt
```

## 🎯 การใช้งาน

### วิธีที่ 1: รันผ่าน Command Line
```bash
streamlit run tiktok_analyzer_ui.py
```

### วิธีที่ 2: รันผ่าน Batch File (Windows)
Double-click `run_ui.bat`

### วิธีที่ 3: รันใน Browser โดยตรง
1. เปิด Command Prompt ใน folder นี้
2. พิมพ์: `streamlit run tiktok_analyzer_ui.py`
3. Browser จะเปิดไปที่ `http://localhost:8501` อัตโนมัติ

## 📊 คุณสมบัติ

### ✨ Main Features
- **🖱️ GUI แบบ Web**: ใช้งานผ่าน browser ง่าย ไม่ต้องใช้ command line
- **📂 File Browser**: เลือกไฟล์ Excel จากโฟลเดอร์ DataInput
- **🔍 Keyword Filtering**: กรองข้อมูลด้วยคีย์เวิร์ดที่สนใจ
- **⚖️ Weight Adjustment**: ปรับน้ำหนักคะแนนตามหมวดหมู่สินค้า
- **📸 Product Images**: แสดงรูปภาพสินค้าจาก product_image URL พร้อม placeholder
- **📦 Product Detail View**: หน้ารายละเอียดสินค้าแบบครบถ้วน พร้อมการนำทาง
- **📈 Interactive Charts**: กราฟแบบโต้ตอบด้วย Plotly
- **💾 Export Results**: ดาวน์โหลดผลลัพธ์ในรูป CSV และ JSON

### 🎨 User Interface
- **Sidebar Controls**: ตัวควบคุมทั้งหมดอยู่ทางซ้าย
- **Real-time Preview**: แสดงข้อมูลไฟล์และการตั้งค่า
- **Progress Tracking**: แถบความคืบหน้าระหว่างการประมวลผล
- **Responsive Design**: ปรับขนาดตามหน้าจอ

### 📊 Analytics & Visualization
- **Summary Metrics**: สถิติสรุปแบบ real-time
- **Top Products Chart**: กราฟ 10 อันดับสินค้าโอกาสสูงสุด
- **GMV vs Sales Scatter**: กราฟความสัมพันธ์ GMV และยอดขาย
- **Product Image Gallery**: แสดงรูปสินค้าในรูปแบบ card layout พร้อมข้อมูล
- **Interactive Tables**: ตารางข้อมูลแบบโต้ตอบ

### 📸 Product Images
- **Auto Detection**: ตรวจหา product_image column อัตโนมัติ
- **Image Caching**: เก็บรูปภาพใน cache 1 ชั่วโมง เพื่อความเร็ว
- **Error Handling**: แสดง placeholder เมื่อโหลดรูปไม่ได้
- **Responsive Layout**: แสดงรูปภาพใน grid 3 คอลัมน์
- **URL Reference**: แสดง URL ต้นฉบับในส่วน expandable

### 📦 Product Detail View
- **Comprehensive Data**: แสดงข้อมูลครบถ้วนทุกฟิลด์จากไฟล์ต้นฉบับ
- **Navigation System**: ปุ่มกลับ และ เลื่อนไปสินค้าถัดไป
- **Organized Layout**: จัดข้อมูลเป็นหมวดหมู่ ง่ายต่อการอ่าน
- **Access Methods**: เข้าได้ 2 วิธี - ปุ่มในการ์ด หรือ dropdown ใต้ตาราง
- **Complete Information**:
  - รูปภาพสินค้าขนาดใหญ่
  - คะแนนและอันดับ
  - ข้อมูลพื้นฐาน (ชื่อ, ร้าน, หมวดหมู่)
  - ยอดขายและรายได้ (7วัน, 30วัน, รวม)
  - ข้อมูลคอนเทนต์ (วิดีโอ, อินฟลูเอนเซอร์)
  - คีย์เวิร์ดและแฮชแท็กทั้งหมด
  - การให้คะแนนแยกตามหัวข้อ
  - ข้อมูลดิบทั้งหมด (สำหรับผู้เชี่ยวชาญ)

## ⚡ Performance

### Parquet Support
- ✅ **With pyarrow**: ประมวลผลเร็ว 5-10 เท่า, ใช้พื้นที่น้อย 50-80%
- ⚠️ **Without pyarrow**: ยังใช้งานได้ แต่ช้ากว่า

### Caching
- **Excel → Parquet**: แปลงครั้งแรกแล้วเก็บไว้
- **Auto Update**: ตรวจสอบไฟล์ใหม่อัตโนมัติ
- **Smart Loading**: ใช้ cache เมื่อไฟล์ไม่เปลี่ยนแปลง

## 🔧 Configuration

### Weight Presets (ตามหมวดหมู่)
- **Beauty/Personal Care**: GMV 35%, Units 25%, Competition 25%, Saturation 15%
- **Electronics**: GMV 55%, Units 15%, Competition 20%, Saturation 10%
- **Fashion**: GMV 45%, Units 25%, Competition 20%, Saturation 10%
- **Home/Tools**: GMV 50%, Units 20%, Competition 20%, Saturation 10%

### Keyword Columns Detected
- High-Volume Keywords
- Long-Tail & Specific Keywords
- TikTok-Optimized Keywords
- Hashtags

## 📁 File Structure

```
Sales Analyzer/
├── DataInput/                  # วางไฟล์ Excel ที่นี่
│   └── *.xlsx
├── tiktok_analyzer_ui.py      # Web UI (ไฟล์หลัก)
├── tiktok_market_analyzer_interactive.py  # Core analyzer
├── requirements.txt           # Python dependencies
├── run_ui.bat                # Windows startup script
└── README_UI.md              # เอกสารนี้
```

## 🐛 Troubleshooting

### ปัญหาที่พบบ่อย

**Q: Browser ไม่เปิดอัตโนมัติ**
A: เปิดเว็บไปที่ `http://localhost:8501` เอง

**Q: ไม่พบไฟล์ในโฟลเดอร์ DataInput**
A: ตรวจสอบว่าไฟล์เป็น .xlsx และอยู่ในโฟลเดอร์ DataInput

**Q: การประมวลผลช้า**
A: ติดตั้ง pyarrow: `pip install pyarrow`

**Q: Error import modules**
A: ตรวจสอบว่าไฟล์ `tiktok_market_analyzer_interactive.py` อยู่ในโฟลเดอร์เดียวกัน

### System Requirements
- Python 3.8+
- RAM: 4GB+ (แนะนำ 8GB+ สำหรับไฟล์ข้อมูลใหญ่)
- Storage: 100MB+ free space
- Browser: Chrome, Firefox, Edge, Safari

## 🎉 Tips & Tricks

1. **ใช้ Parquet**: ติดตั้ง pyarrow เพื่อความเร็วสูงสุด
2. **Keyword Strategy**: ใส่คีย์เวิร์ดกว้าง ๆ ก่อน แล้วค่อยเจาะจง
3. **Weight Tuning**: ปรับน้ำหนักตามกลยุทธ์ธุรกิจ
4. **Batch Analysis**: รัน multiple files โดยเปลี่ยนไฟล์ใน DataInput
5. **Export Smart**: ใช้ Full CSV สำหรับการวิเคราะห์เพิ่ม, Top-N สำหรับ action items