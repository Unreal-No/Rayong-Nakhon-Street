# Rayong Nakhon Street

เมืองจำลองเทศบาลนครระยอง เริ่มจากปากน้ำระยอง–แหลมเจริญ
แนวทาง: สร้างเมืองให้ตำแหน่งตรงของจริงใน Blender → เรนเดอร์ depth → ให้ Tela วาดเป็นวิดีโออนิเมะบน GPU เช่า

![มุมสูงปากแม่น้ำ](docs/aerial.jpg)

## เปิดดูเมือง
เปิด `output/rayong_paknam.blend` (บันทึกจาก Blender 5.3)
ถ้าเวอร์ชันเก่ากว่าเปิดไม่ได้ ให้เปิด Blender แล้วรัน `blender/build_city.py` ในแท็บ Scripting แทน

- อาคารแบ่งเป็นตารางละ 500 ม. ใน collection `02_Buildings` ถ้าเครื่องหน่วงให้ปิดตาตารางที่ไม่ใช้
- 1 หน่วย = 1 เมตร, X = ตะวันออก, Y = เหนือ, จุดกำเนิดคือ 12.656, 101.270 (UTM 47N)

## สร้างใหม่จากต้นทาง
```bash
pip install -r requirements.txt
python scripts/fetch_overture.py
python scripts/build_layers.py
blender -b --factory-startup -P blender/build_city.py -- output/rayong_paknam.blend
```
แก้พื้นที่หรือรุ่นข้อมูลได้ใน `config.json` ส่วน `scripts/check_blend.py` ใช้ตรวจผลลัพธ์ (ต้อง `pip install bpy`)

## อะไรจริง อะไรประมาณ
| ข้อมูล | สถานะ |
|---|---|
| ตำแหน่งและรูปผังอาคาร แนวถนน แม่น้ำ ชายฝั่ง | จากแผนที่ ส่วนใหญ่ของผังอาคารมาจาก AI อ่านภาพดาวเทียม |
| ความสูงและชนิดอาคาร | **ประมาณ** จากขนาดผังและระยะถึงถนนใหญ่ (มีจำนวนชั้นจริงแค่ 6 หลัง) |
| ความกว้างถนนและคลองเล็ก | **ประมาณ** ตามประเภท |
| ระดับพื้นดิน | **แบนราบ** ทั้งพื้นที่ สะพานยังไม่ยกตัว |
| แลนด์มาร์ก (`data/landmarks.json`) | **ต้องยืนยันพิกัด** ยังไม่มีพระเจดีย์กลางน้ำ เพราะไม่พบพิกัดในข้อมูล |

## แหล่งข้อมูลและสัญญาอนุญาต
- [Overture Maps Foundation](https://overturemaps.org) รุ่น 2026-12-16.0
- © OpenStreetMap contributors, [ODbL](https://www.openstreetmap.org/copyright)
- Google Open Buildings (CC BY 4.0) และ Microsoft ML Buildings (ODbL)

ข้อมูลใน `data/` และไฟล์เมืองที่สร้างจากข้อมูลนี้ต้องแสดงเครดิตข้างต้นเมื่อเผยแพร่
