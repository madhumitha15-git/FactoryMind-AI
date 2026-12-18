# Troubleshooting Guide: Power Failure (PWF) & Tool Wear Failure (TWF) (GUIDE-PWF-TWF-09, Rev 3.0)

## 1. Power Failure (PWF) Diagnostics
### Page 1 — Mechanical Power Envelope
Mechanical shaft power is computed as:
`Power (W) = Torque (Nm) × Rotational Speed (rad/s) = Torque × (RPM × 2π / 60)`

- **Safe Operating Power Band**: **3,500 W to 9,000 W**.
- **Under-Power Fault (< 3,500 W)**: Indicates belt slippage, VFD under-voltage, broken drive coupling, or lost phase on spindle motor.
- **Over-Power Fault (> 9,000 W)**: Indicates excessive depth of cut, seized bearing, or servo drive current limit excursion.

### Page 2 — PWF Corrective Actions
1. Inspect VFD DC bus voltage and inverter fault history log.
2. Check drive belt tension and motor-to-spindle coupling keyway for wear.
3. Validate CNC feed-rate override and CAM toolpath radial engagement.
4. Required Tools: True-RMS clamp multimeter, belt tension gauge, thermal imaging camera.

## 2. Tool Wear Failure (TWF) Diagnostics
### Page 3 — Tool Wear Lifecycle & Replacement
- **Normal Wear**: 0 – 150 minutes cumulative cutting time.
- **Warning Zone**: 150 – 199 minutes; schedule tool change at next cycle boundary.
- **Critical Zone**: >= 200 minutes (high probability of catastrophic insert fracture between 200 and 240 minutes).

### Page 4 — TWF Preventive Actions
1. Perform automated optical/laser tool presetter wear measurement.
2. Replace worn tool assembly and reset tool wear counter in CNC offset table.
3. Inspect toolholder taper (BT40/HSK-A63) for fretting corrosion and clean with lint-free wiper.
4. Required Tools: Tool presetter / optical loupe, torque spanner for retention knob, new coated carbide endmill/insert set.
