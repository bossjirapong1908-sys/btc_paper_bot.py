# btc_paper_bot.py

บอทเทรดจำลอง BTC/USDT 6 กลยุทธ์ (แท่ง 15 นาที ราคาสาธารณะจาก Binance ไม่มีการส่งคำสั่งซื้อขายจริง)

- `btc_paper_bot.py` – สคริปต์ต้นฉบับ
- `btc_paper_bot_v2.py` – ทุนบอทละ $20 ตั้งตัวคูณเอง และสร้างรายงาน `btc_report.html`
- `btc_report.png` – ภาพรายงาน ณ 24/12/2026 07:45 น.
- `tools/compare_v1_v2.py` – เทียบจังหวะเข้าออกของสองเวอร์ชันด้วยข้อมูลจำลอง
- `tools/screenshot.js` – แปลงรายงานเป็น PNG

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

รอบทดสอบกำหนดใน `START` / `END` (v2 จบสิ้นวันอาทิตย์ 27/12/2026 ส่วนต้นฉบับจบ 24/12 14:00) ส่วนทุน ความเสี่ยงต่อไม้ และเพดานตัวคูณอยู่ที่บรรทัด `CAPITAL,RISK,MAX_LEV`

## ข้อจำกัดที่รู้แล้ว (ยังไม่ได้แก้)

- บอท 2–6 ที่เข้าไม้ในแท่งสุดท้ายจะไม่ถูกปิดไม้
- บอท 3 อาจเข้าที่ราคาเลย TP1 ไปแล้ว และบอท 1 อาจเข้าที่ราคาเลย SL ไปแล้ว
- SL ถือว่าได้ราคาตรงเสมอ และแท่งที่ถึง TP1 ไม่เช็กการย้อนมาจุดคุ้มทุน ผลจึงอาจดีกว่าจริง
