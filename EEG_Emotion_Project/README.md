# EEG Studio • S01
Windows x64 + Python 3.14 พร้อม Tkinter ดับเบิลคลิก setup.bat ครั้งแรก แล้วเปิด launch_recorder.bat
ปิดโปรแกรมอื่นที่ใช้พอร์ตเดียวกันก่อน เปิดเพียงหนึ่ง Recorder

1. ถอดสายชาร์จ ใช้แบตเตอรี่เท่านั้น ขอความยินยอมก่อนติดเซนเซอร์ Fp1 และขั้วที่หู ผู้ทดลองหยุดได้ทุกเมื่อ
2. Refresh เลือกพอร์ตของ receiver แล้ว Connect ตรวจกราฟและ Poor 0 รอให้ค่าคงที่อย่างน้อย 3 วินาที
3. ทดสอบกะพริบตาก่อนช่วงวัดนิ่ง แล้วกด Pilot นั่งนิ่ง 15 วินาที ต้องได้ PASS หรือ WARNING ในการเชื่อมต่อเดียวกัน กรณี WARNING ให้กด Start แล้วตอบยืนยันคำเตือนก่อนยืนยันความยินยอม
4. เลือกคลิปใดก่อนก็ได้ หรืออัดซ้ำได้โดยสร้างไฟล์ใหม่ เครื่องหมาย ✓ หมายถึงมีผล PASS หรือ WARNING แล้ว เลข 1–3 positive (1) และ 4–6 negative (0) ใช้เลขแทนคลิปเดิมทุกครั้ง
5. Start recording ยืนยันความยินยอม นั่งนิ่งลืมตา 30 วินาที เมื่อขึ้น wait ให้เริ่มคลิปและกดปุ่มยืนยันทันที เก็บ stimulus 60 วินาที ปรับเวลาก่อน Start ได้
6. กด Valence / Save ให้คะแนน 1–9 โดย 5 เป็นกลาง คะแนนกลางหรือขัดกับคลิปจะถูก flag และไม่เปลี่ยน label พัก 30–60 วินาที ตรวจ CSV, JSON และกราฟคลิปแรกที่ผ่านเกณฑ์ ก่อนยืนยันเก็บคลิปอื่น
7. Stop หรือหลุดจะเก็บ partial.csv ห้ามนำไปรวมกับ trial สำเร็จ หากไฟดับอาจเสียข้อมูลท้ายไฟล์และไม่มี JSON โปรแกรม flush ทุก 128 samples ระหว่างบันทึก
8. Open dataset เปิด dataset/raw/S01 ส่วนผล Pilot เก็บเฉพาะ JSON ใน results และภาพใน plots ไม่มี CSV ทดลองจำลองใน Dataset

## CLI
จากโฟลเดอร์นี้ ใช้พอร์ตที่ตรวจแล้วแทน PORT
```
.venv\Scripts\python -m serial.tools.list_ports -v
.venv\Scripts\python -m scripts.recorder --port PORT
.venv\Scripts\python -m scripts.recorder --port PORT --clip 1 --label positive --baseline 30 --duration 60
```
คำสั่งสุดท้ายทำ Pilot ก่อนเริ่ม trial ใช้ Ctrl+C หยุด ห้ามเปิดพอร์ตพร้อม GUI

## การตีความ
timestamp คือ host receive UTC ต่อชุดไบต์ ไม่ใช่ ADC time มีความหน่วงจาก buffer และการกดปุ่ม sample_index นับเฉพาะที่รับได้ จึงตรวจการสูญหายไม่ได้ทุกกรณี
baseline และ wait มี label -1 แยก segment ทุก phase และ gap นับ wait ใน coverage รวม แต่ตรวจ rate และจำนวนแยก baseline/stimulus ด้วย
config.yaml ใช้ไวยากรณ์ JSON ที่เป็น YAML ได้ เกณฑ์ Pilot ยังไม่ผ่านการ optimize
Poor 0 อายุไม่เกิน 3 s ถือว่า valid ขั้นต่ำ 90% ช่วง 90% ถึงต่ำกว่า 95% เป็น WARNING เป้าหมาย 95% rate 486.4–537.6 Hz ต่อ phase และรวม gap >0.25 s หรือ parser error ทำให้ FAIL
flatline 256 samples เท่ากัน saturation |raw| ≥2047 และ duration ต่างเกิน 0.1 s ทำให้ FAIL
WARNING สำหรับ amplitude หรือผลต่างติดกันเกิน 6 เท่าของ robust sigma จาก baseline (Pilot ใช้ทั้งช่วง) เป็นเพียงสัญญาณเตือน EOG/EMG แยกชนิดจริงไม่ได้
กราฟ PSD ใช้ 512 Hz ตามสเปก รวมช่วง wait และช่องว่างโดยเรียงตาม sample ที่รับจริง ใช้ตรวจเบื้องต้นเท่านั้น
ความคืบหน้านับคลิปที่บันทึกครบและไม่ FAIL รวม WARNING ควรทบทวน artifact เองก่อนใช้ข้อมูล


