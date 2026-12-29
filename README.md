# Rayong Nakhon Street

เมืองจำลองเทศบาลนครระยอง เริ่มจากปากน้ำระยอง–แหลมเจริญ
แนวทาง: สร้างเมืองให้ตำแหน่งตรงของจริงใน Blender → เรนเดอร์ depth → ให้ Tela วาดเป็นวิดีโออนิเมะบน GPU เช่า

![มุมสูงปากแม่น้ำ](docs/aerial.jpg)

## ถนนต้นแบบ: ถนนตากสินมหาราช
![ถนนต้นแบบ](docs/street.jpg)

เปิด `output/street_taksin.blend` แล้วกด Play เพื่อดูกล้องเคลื่อน 4.5 วินาที (107 เฟรม)
ช่วงยาว 181 ม. มีตึกหน้าถนน 24 หลัง แบ่งเป็น 78 คูหา

- **จริง:** แนวถนน ตำแหน่ง ความกว้าง และความลึกของตึก
- **ประมาณ:** หน้าตาตึก สี จำนวนชั้น เสาไฟ รถ และต้นไม้ เป็นตึกแถวไทยทั่วไป รอปรับตามรูปถ่ายจริง
- ผังอาคาร 12 หลังล้ำทางเท้า จึงเล็มหน้าตึกออก (สูงสุด 4.4 ม.) ดูค่าได้ที่ `trimmed_m` ใน Custom Properties
- เปลี่ยนถนนได้ที่ `street` ใน `config.json` (ใช้ได้กับช่วงถนนที่ตรง)

### ปรับให้เหมือนของจริง
![ผังหมายเลขตึก](docs/street_plan.png)

ใส่ลักษณะจริงตามหมายเลขตึกใน `data/street_overrides.json` แล้วรัน `blender/build_street.py` ใหม่ เช่น
```json
{"R1": {"floors": 2, "wall": "w_mint", "style": "wood", "roof": "roof_rust", "units": 3, "note": "ร้านขายยา"}}
```
- `wall`: w_cream, w_white, w_mint, w_blue, w_pink, w_yellow, w_grey
- `style` (ชั้นบน): wood = บานไม้, band = กระจกยาว, balcony = ระเบียง
- `roof`: flat = ดาดฟ้า, roof_rust, roof_teal, roof_tile, roof_grey

## ช็อต 01: ส่งให้ Tela
`shots/shot01/` มีของครบสำหรับรันบน GPU เช่า

| ไฟล์ | คืออะไร |
|---|---|
| `depth.mp4` | โครงภาพ 1280×704, 107 เฟรม, 24 fps (ใกล้ = ขาว) |
| `ref_layout.png` | ภาพสีเฟรมแรก ใช้อ้างอิงสีและผัง |
| `prompt.txt` | คำอธิบายสไตล์ |
| `run_tela.sh` | โหลดโมเดลและสร้างวิดีโอ (**ยังไม่ได้ทดสอบบน GPU จริง**) |

ลอง `FRAMES=22 ./run_tela.sh` ก่อนเสมอ ถ้าภาพถูกทางค่อยรันเต็มช็อต
เรนเดอร์ depth ใหม่: `python scripts/render_depth.py output/street_taksin.blend CAM_Street_Dolly shots/shot01`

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
python scripts/build_street.py
python scripts/street_plan.py
blender -b --factory-startup -P blender/build_street.py -- output/street_taksin.blend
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
