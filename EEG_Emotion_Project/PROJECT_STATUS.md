# สถานะ EEG Recorder
ตรวจ D:\349 ด้วย Get-ChildItem -Recurse อ่าน handoff, DOCX ผ่าน zipfile + ElementTree และข้อความ PDF หน้า 42, 61–62, 78–92 ผ่าน pypdf (บางหน้ามีเฉพาะภาพหรือข้อความอ่านได้ไม่ครบ) ไม่พบไฟล์ brief และ accuracy guide แยก
ตรวจ 01_record_raw_eeg.py และ raw_capture.py ใช้ decode เดิม ปรับ malformed row และแยก error counters ไม่ reset buffer ตอนเปลี่ยน phase
ไม่มีการเปิดข้อมูลทดลองเดิมหรือโมเดล ไม่มี ML ไม่มีการเข้าถึง S02 stimulus

## คำสั่งจริงและผล
- [environment]::OSVersion และ [environment]::Is64BitOperatingSystem ได้ Windows NT 10.0.26300 x64
- py -0p, where.exe python, python -V พบ 3.12 และ 3.14.5 ใช้ 3.14.5 x64 พร้อม tkinter แยกจาก EEG_Project/eeg_env
- Get-CimInstance Win32_SerialPort ถูกปฏิเสธ ใช้ .venv\Scripts\python -m serial.tools.list_ports -v พบ COM1 ACPI และ COM3 CH340 VID 1A86 PID 7523 ผู้ใช้ยืนยันตัวรับ TGAM
- python -m venv .venv แล้ว .venv\Scripts\python -m pip install pyserial numpy matplotlib pytest pypdf ผ่านหลังขอสิทธิ์เครือข่าย (ครั้งแรก WinError 10013)
- .venv\Scripts\python -m pip freeze | Set-Content -Encoding ascii requirements.txt และ .\setup.bat สำเร็จ pip check ไม่มีปัญหา
- .venv\Scripts\python -m pytest -q ผ่าน 20 ครั้งทดสอบ รวม mock disconnect 2048 samples ตรวจไฟล์และบัฟเฟอร์แสดงผล 1536 samples และสร้างภาพ Raw/PSD ใน tmp_path ไม่ได้ทดสอบ throughput ของฮาร์ดแวร์ในกรณีนี้
- .venv\Scripts\python -m scripts.recorder --help สำเร็จ
- .\launch_recorder.bat --smoke exit 0 และ Start-Process -FilePath .\launch_recorder.bat -WindowStyle Hidden ตามด้วย Get-Process python พบหน้าต่าง EEG Studio PID 22860 Responding True

ยังไม่ยืนยัน Hardware Pilot หรือ T01 ห้ามเก็บอีก 5 คลิปก่อนตรวจ T01 จริง

## ตรวจผล Hardware Pilot 25 ธ.ค. 2026
ตรวจ .\launch_recorder.bat --help และ .venv\Scripts\python -m serial.tools.list_ports -v สำเร็จ พบ COM3 CH340 อ่าน results/pilot*.json ด้วย Python json พบ 4 รอบครบเวลา FAIL ทุกครั้ง และหยุดเอง 1 รอบ รอบล่าสุด 16:29:57 ได้ 7707 samples ใน 15 s, 513.789 Hz, checksum 0, gaps 0, valid 26.573% ต่ำกว่า 95% และ |raw| ≥2047 จำนวน 295 samples ยังไม่มี T01 ให้ตรวจ ต้องทดสอบ Pilot ใหม่

## ปรับขั้นต่ำตามคำขอ
config.yaml ใช้ coverage 0.90 และ target 0.95 ทั้ง Pilot และ Trial ค่าต่ำกว่าเป้าหมายแต่ถึงขั้นต่ำหรือสงสัย artifact เป็น WARNING ต้องยืนยันใน GUI/CLI เงื่อนไข FAIL อื่นยังเดิม
.venv\Scripts\python -m pytest -q ผ่าน 25 รายการ รวมการจำลอง 7306/7704 และ 85 samples ที่มี amplitude สูง ทดสอบการยืนยันและเริ่มผ่าน mock ไม่แก้ผลเดิม
Start-Process -FilePath .\launch_recorder.bat -WindowStyle Hidden และ Get-Process python พบ EEG Studio PID 10980 Responding True ยังไม่ได้ทำ Pilot จริงด้วยเกณฑ์ใหม่

## เลือกคลิปอิสระ
ยกเลิกลำดับบังคับทั้ง GUI และ CLI ตรวจคลิปแรกที่ผ่านเกณฑ์ก่อนบันทึกคลิปอื่น เลือกซ้ำได้ ไฟล์เดิมคงอยู่
ตรวจ review() กับ CSV/JSON T01 เดิม โครงสร้างและจำนวนตรงกัน แต่ FAIL valid 57.381% saturation 10 ยังไม่นับความคืบหน้า
.venv\Scripts\python -m pytest -q ผ่าน 32 รายการ รวมเริ่มได้ทุกคลิปและเลือก 6 ต่อด้วย 3 ทดสอบ .\launch_recorder.bat --help และ Start-Process -FilePath .\launch_recorder.bat -WindowStyle Hidden พบ PID 22548 Responding True ยังไม่ได้อัดข้อมูลใหม่

## ปิดรับข้อมูล S01 ตามคำขอผู้ใช้
.venv\Scripts\python -m scripts.audit_s01 ตรวจครบ 6 คู่ 280193 แถว รายการอ้างอิง results/S01_manifest_20261225_165941.json และรายงาน results/S01_audit_20261225_165941.md ยึดชุดนี้แทนผล T01 เก่าที่เคยตรวจ ไม่รวม T05 partial ตรวจ T06 เพิ่มด้วย itertools.groupby พบช่วง valid ไม่อิ่มตัวยาวสุด 517 samples ใน stimulus
.venv\Scripts\python -m pytest -q ผ่าน 32 รายการ ไม่มีการแก้ raw, ฝึก ML หรือเปิดข้อมูล S02 ไม่ต้องเก็บเพิ่ม

## ส่งต่องาน 25 ธันวาคม 2026
อ่าน HANDOFF.md เพื่อเริ่มบนเครื่องใหม่ py -3.14 -m scripts.verify_s01 ตรวจ SHA-256 ตรง 12/12 ไฟล์ .venv\Scripts\python -m pip check ผ่าน และ .venv\Scripts\python -m pytest -q ผ่าน 32 รายการ
ชุดย้ายเครื่องรวมโค้ด เอกสารต้นทาง S01 กราฟของหกคลิปตาม manifest และ T05 partial สำหรับตรวจย้อนหลัง ไม่รวม .venv, cache, ผลทดสอบ Pilot แยก, กราฟรอบเก่า หรือโมเดลเดิม
