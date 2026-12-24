# btc_paper_bot.py

บอทเทรดจำลอง BTC/USDT 6 กลยุทธ์ (แท่ง 15 นาที ราคาสาธารณะจาก Binance ไม่มีการส่งคำสั่งซื้อขายจริง)

- `btc_paper_bot.py` – สคริปต์ต้นฉบับ
- `btc_paper_bot_v2.py` – ทุนบอทละ $20 ตั้งตัวคูณเอง และสร้างรายงาน `btc_report.html`
- `btc_report.png` – ภาพรายงานรุ่น 2 ล่าสุด (เวลาอยู่ในภาพ)
- `tools/compare_v1_v2.py` – เทียบจังหวะเข้าออกของสองเวอร์ชันด้วยข้อมูลจำลอง
- `tools/screenshot.js` – แปลงรายงานเป็น PNG

## อัปเดตทั้งสองรุ่น

`python btc_update.py` รันทั้งสองรุ่นและสร้าง `btc_update.html` ตารางอันดับรวม (ภาพล่าสุด: `btc_update.png`)
ครบ 5 วัน (29/12/2026 08:00) เก็บเฉพาะบอทที่กำไร

## รุ่น 3

- `btc_paper_bot_v3.py` – วิธีใหม่ที่ผ่านการคัดด้วยข้อมูลจริงปี 2018–2026 เสี่ยง 2% ต่อไม้ สร้าง `btc_report_v3.html`
- `btc_report_v3.png` – ภาพผลคัดเลือกและสถานะล่าสุด (เวลาอยู่ในภาพ)
- `research/strategies.py` – วิธีเทรดทั้ง 6 และเครื่องจำลอง
- `research/evolve.py` – เลือกค่าจาก 2018–2024 แล้วสอบกับ 2025–ปัจจุบัน
- `research/test_no_lookahead.py` – ตรวจว่าสัญญาณไม่ใช้ข้อมูลอนาคต

```
python btc_paper_bot_v3.py
# ทำผลคัดเลือกใหม่
cd research && python download.py m15.pkl && python evolve.py m15.pkl && python test_no_lookahead.py m15.pkl
```

ไม่ควรปรับค่าซ้ำโดยดูผลช่วงสอบ เพราะช่วงสอบจะไม่ใช่ข้อมูลที่ไม่เคยเห็นอีกต่อไป

## วิธีรัน

```
pip install -r requirements.txt
python btc_paper_bot_v2.py
python tools/compare_v1_v2.py
```

ทำไฟล์รูป (ไม่จำเป็นต้องทำก็ดูรายงาน HTML ได้):

```
npm install --no-save playwright @fontsource/noto-sans @fontsource/noto-sans-thai
npx playwright install chromium
node tools/screenshot.js btc_report.html btc_report.png
```

รอบทดสอบกำหนดใน `START` / `END` (v2 จบ 29/12/2026 08:00 พร้อมเส้นตาย 5 วันของรุ่น 3 ส่วนต้นฉบับจบ 24/12 14:00) ส่วนทุน ความเสี่ยงต่อไม้ และเพดานตัวคูณอยู่ที่บรรทัด `CAPITAL,RISK,MAX_LEV`

## ข้อจำกัดที่รู้แล้ว (ยังไม่ได้แก้)

- บอท 2–6 ที่เข้าไม้ในแท่งสุดท้ายจะไม่ถูกปิดไม้
- บอท 3 อาจเข้าที่ราคาเลย TP1 ไปแล้ว และบอท 1 อาจเข้าที่ราคาเลย SL ไปแล้ว
- SL ถือว่าได้ราคาตรงเสมอ และแท่งที่ถึง TP1 ไม่เช็กการย้อนมาจุดคุ้มทุน ผลจึงอาจดีกว่าจริง
