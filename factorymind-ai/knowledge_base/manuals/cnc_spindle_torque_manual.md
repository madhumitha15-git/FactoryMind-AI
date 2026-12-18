# Industrial CNC Spindle & Torque Maintenance Manual (Doc ID: MAN-SPINDLE-2026, Rev 2.1)

## 1. Equipment Scope
Applies to FactoryMind monitored machining centers across AI4I quality variants:
- **Type L (Low-duty / High-throughput)**: Standard spindle rated continuous torque <= 48 Nm, max peak 60 Nm.
- **Type M (Medium-duty Precision)**: Continuous torque <= 55 Nm, max peak 68 Nm.
- **Type H (Heavy-duty Alloy Machining)**: Continuous torque <= 62 Nm, max peak 75 Nm.

## 2. Overstrain & Torque Anomaly Thresholds
### Page 1 — Operating Envelope
Excessive mechanical torque combined with accumulated tool wear directly drives **Overstrain Failure (OSF)**.
- **Warning Torque Range**: 50.0 Nm – 60.0 Nm sustained.
- **Critical Torque Threshold**: > 62.0 Nm (or `Tool wear * Torque > 11,000 min·Nm` for Type L, `12,000` for Type M, `13,000` for Type H).
- **Normal Rotational Speed**: 1,300 – 1,800 rpm under load. Speed dropping below 1,250 rpm while torque rises above 55 Nm indicates severe cutting resistance or bearing drag.

### Page 2 — Inspection & Corrective Maintenance Steps
When high torque or OSF risk is flagged:
1. **Verify Spindle Load & Current Draw**: Compare drive current against baseline at 1,500 rpm no-load.
2. **Inspect Cutting Tool Geometry**: Check insert chipping, flank wear, and built-up edge; replace inserts if `tool_wear_min >= 180` min.
3. **Check Chuck & Workpiece Clamping**: Verify hydraulic chuck pressure and fixture alignment to eliminate eccentric load spikes.
4. **Spindle Bearing & Lubrication Check**: Inspect angular contact bearings for pitting, acoustic vibration, and oil-air mist lubrication pressure (nominal 2.2 bar).
5. **Required Tools & Parts**:
   - Torque wrench (calibrated 10–100 Nm)
   - Dial indicator (0.001 mm resolution) for spindle runout check
   - Replacement carbide cutting inserts (ISO grade matching L/M/H)
   - Spindle bearing grease / ISO VG 32 lubrication oil
