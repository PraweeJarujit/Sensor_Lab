# EEG S01
สื่อสารภาษาไทย อ่าน ../EEG_Project/AGENTS_EEG_HANDOFF.md และ PROJECT_STATUS.md ก่อนทำงาน
ห้ามเปิด S02 stimulus ก่อน Model Freeze ห้ามฝึกโมเดลในรอบ Recorder
ใช้ข้อมูลจริงเมื่อผู้ทดลองยินยอมเท่านั้น เก็บในเครื่อง ห้ามเขียนทับข้อมูลและโมเดล
ใช้ .venv\Scripts\python -m pytest -q ทดสอบด้วย mock ใน tmp_path เท่านั้น
เลือกคลิปได้อิสระ ตรวจ Pilot และตรวจคลิปแรกที่ผ่านเกณฑ์ก่อนเปลี่ยนคลิป

อ่าน HANDOFF.md ก่อนเริ่มงานบนเครื่องใหม่ ปิด S01 แล้ว ไม่เก็บเพิ่ม ใช้เฉพาะ recordings จาก results/S01_manifest_20261225_165941.json
