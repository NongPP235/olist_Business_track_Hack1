# Olist Campaign Lab — Design System 2.1

ปรับด้วย Hallmark ตาม brief วันที่ 2 ธันวาคม 2026: สำหรับอาจารย์ดูเดโม, รายชื่อร้านเสี่ยงเป็นส่วนหลัก, หน้าสว่างโปร่ง, เมนูด้านบน และปุ่มสาธิตโดยใช้ข้อมูลในเครื่องจริง

ไฟล์ระบบปัจจุบัน: frontend/design.md, frontend/src/tokens.css, frontend/src/base.css และ frontend/src/styles.css

Visual thesis: พื้นหลังสีขาว น้ำเงินเป็นสีหลัก เหลืองเป็นจุดเน้น และตัวอักษรเข้มที่อ่านข้อมูลได้รวดเร็วในงาน Olist Operations

Content plan: คิวร้านค้า → แผนออเดอร์/สต็อก/ทีม → จำลองความเสี่ยงและต้นทุน → เปรียบเทียบและบันทึกแผน

Interaction thesis: navigation เปลี่ยนสถานะอย่างรวดเร็ว; drawer รายร้านเลื่อนเข้าและกัก focus; filter และ simulation แสดง loading/error และไม่เปลี่ยนผลเงียบ ๆ

## Foundations

Updated 3 December 2026 by user request: blue + yellow on a white background.

| Token | Value | Use |
| --- | --- | --- |
| blue / color-accent | oklch(48% .185 262) | ปุ่มหลัก ลิงก์ โลโก้ และกราฟ |
| yellow / color-secondary | oklch(86% .15 92) | ปุ่มลองเดโมและเส้นเน้นแท็บที่เลือก |
| color-secondary-paper | oklch(96% .06 95) | พื้นเหลืองอ่อนของแท็บและข้อมูลให้ตรวจสอบ |
| canvas / color-paper | #fff | พื้นหลังขาว |
| color-paper-2 | oklch(98% .004 260) | พื้นรองเทาอมฟ้าอ่อน |
| ink | oklch(25% .028 260) | ข้อความหลักน้ำเงินเข้ม |
| muted | oklch(46% .022 260) | ข้อความรอง |
| success | oklch(42% .055 155) | สถานะผ่านพร้อมข้อความกำกับ |
| amber / warning | oklch(43% .085 85) | ข้อความเตือนเข้มบนพื้นเหลืองอ่อน |
| red / error | oklch(46% .080 28) | ข้อผิดพลาดหรือผลติดลบ |

Blue buttons use white text; yellow buttons use dark navy text. Hover darkens the corresponding brand color, and focus rings remain blue. Yellow is a background/emphasis color rather than small text on white. Surface chroma stays low so tables and forms remain easy to scan. The Design system view reads CSS tokens directly. Model evaluation tables and pages are internal only.

Typography: K2D สำหรับภาษาไทย ภาษาอังกฤษ และตัวเลข จากไฟล์ที่ผู้ใช้ให้ใน font/K2D.zip ใช้น้ำหนักจริง 400/500/600/700 ผ่าน frontend/src/fonts.css และ src/assets/fonts/k2d/; fallback คือ Segoe UI/Tahoma. ไม่มีการโหลดฟอนต์จากภายนอก และเก็บ SIL Open Font License ใน public/licenses/k2d/OFL.txt.

Spacing: 4/8/12/16/24/32/48 px. Radius: 4–9 px. ปุ่มสูงอย่างน้อย 40px. ไม่ใช้สีเพียงอย่างเดียวอธิบายสถานะ.

## Components and behavior

- Top navigation พร้อมชื่อเมนู; active state พร้อม aria-current. เมนูมือถือเลื่อนในแถบของตนเองโดยหน้าไม่ล้น
- Metric strip แบบแบ่งด้วยเส้น ใช้หน่วยและช่วงเวลาที่ใกล้ตัวเลข.
- Historical trend: SVG พร้อม accessible name, train/validation/holdout แตกต่างกันด้วยคำอธิบายและพื้นหลัง.
- Seller table: search/state/risk/sort/pagination, loading/empty/error, CSV export.
- Seller drawer: native dialog, Escape, focus trap/restore; แผน stock ไม่กรอกเท่ากับ unknown ไม่ใช่ zero.
- Simulation form: ขอบเขตค่าชัดเจน, submit คำนวณ, แจ้งผลเก่าหลังเปลี่ยนค่า, แยกสมมติฐานและผลจริง.
- Model evidence is stored internally; the website has no model-results page or navigation item.
- Guided demo: ปุ่มเริ่มสาธิตเลือกร้านอันดับแรกจาก API ในเครื่อง แล้วเปิดแผนร้านและพาไปแบบจำลองผลลัพธ์ โดยไม่สร้างยอดสินค้าหรือผลกำไรสมมติให้ดูเป็นข้อมูลจริง
- หน้าภาพรวมย้ายตารางร้านขึ้นก่อนกราฟ. ค่าคลาดเคลื่อน 83% ยังคงเห็นได้ ส่วนคำว่า WAPE เปิดดูเพิ่มได้

Responsive: เมนูด้านบน; workspace สองคอลัมน์เปลี่ยนเป็นคอลัมน์เดียว; แถวร้านค้าจัดข้อมูลใหม่บนมือถือเพื่อให้เห็นคะแนนเสี่ยงและปุ่มดูแผน; ตารางรายละเอียดสินค้ากว้างเลื่อนภายในพื้นที่ของตนเอง; dialog เต็มหน้าบนมือถือ

Motion: 180–240ms สำหรับ hover, entrance และ drawer. เคารพ prefers-reduced-motion.

Quality targets: keyboard navigation, visible focus, labels, skip link, headings, no page-level overflow at 390px and 1440px. ตรวจจริงใน browser ก่อนส่งมอบ; ไม่อ้างว่าได้รับ certification ด้าน accessibility.

Source of truth: frontend/src/tokens.css, frontend/src/styles.css and Design system view in frontend/src/App.tsx. ผลตรวจและภาพก่อน–หลังอยู่ใน frontend/.hallmark/ และ artifacts/ui_redesign_report.json
