# Pre-Fabrication Design Checklist

Values here come from datasheets, calculation, or the project's
`design-intake.md` (the `konnect` skill's design intake record), never from a
typical value. An item that needs a record field which is missing or a
`hypothesis` is `INCOMPLETE` and names that field.

## Schematic Review

This review checks the design record; it does not redo the design. To
re-derive a value or decide a check, use the `kicad-schematic` skill's
`references/electrical-design.md`. When a design has no record, or no row for
a value, report each untraceable value as "unverified value": not a defect on
its own, and not a fabrication blocker unless the value is shown to be wrong.

### Design record
- [ ] Every block cites its baseline (document, revision, figure) under `circuit departures` in `design-intake.md`, and each departure has a reason
- [ ] Every derived value matches its row under `calculations`, and each input traces to a datasheet, a cited standard, or the intake record
- [ ] Every `hypothesis` input (stray or bus capacitance) has been rechecked after layout
- [ ] Every required electrical check has a result under `electrical checks`

### Power
- [ ] Every IC's decoupling network matches its datasheet or application circuit, with effective capacitance after DC-bias loss
- [ ] Bulk capacitance on each rail matches the regulator or source datasheet and the `rails` load
- [ ] Every part's worst-case pin voltage stays within its recommended operating conditions
- [ ] Power sequencing follows each IC's datasheet, and inrush stays within the source limit in `rails`
- [ ] Power indicator LED (optional but recommended for debug)
- [ ] Reverse polarity protection on external power input
- [ ] Voltage regulator output cap per datasheet recommendation
- [ ] PWR_FLAG on power nets without power-output pins (prevents ERC error)

### Signal Integrity
- [ ] I2C pull-ups match calculation: bus capacitance and rise time bound the maximum, sink current the minimum
- [ ] SPI chip select lines have pull-ups (prevent floating during boot)
- [ ] Reset network matches the IC datasheet or application circuit; no reset or enable pin floats, and each meets its threshold range
- [ ] Strapping and boot-mode pins reach the required level during the sampling window, with nothing else on the net overriding them
- [ ] Every driver and receiver pair meets VOH(min) ≥ VIH(min) and VOL(max) ≤ VIL(max), or has a recorded level shifter
- [ ] Unused op-amp inputs tied to known state
- [ ] Crystal load caps match their recorded calculation from the crystal's CL
- [ ] ADC reference has dedicated decoupling

### Protection
- [ ] ESD protection on external-facing interfaces (USB, Ethernet, GPIO headers), on the connector-side net ahead of any branch
- [ ] TVS diodes on power inputs (if external power); standoff and clamp checked against the line and the protected pin
- [ ] Current limiting resistors on LEDs
- [ ] Gate resistors on MOSFET drivers (prevent ringing)

### Connectivity
- [ ] No unconnected pins (except NC pins marked with no-connect)
- [ ] No floating inputs on logic ICs
- [ ] All nets have at least 2 connections (no single-pin nets)
- [ ] No shorted nets (distinct nets accidentally merged)

## PCB Review

### Mechanical
- [ ] Board outline is closed (no gaps)
- [ ] Mounting holes placed and correct diameter
- [ ] Connector positions accessible from enclosure
- [ ] Keep-out zones around antennas/RF sections
- [ ] Board dimensions match the `mechanical` enclosure limits

### Routing
- [ ] No unrouted nets (ratsnest clear)
- [ ] Power traces sized by calculation from `rails`, `stackup` and `environment` (see the `kicad-pcb` trace-width reference)
- [ ] Differential-pair skew measured and within the interface's budget; this is a separate check, since `route_differential_pair` does no length matching
- [ ] No acute angles on traces (acid traps)
- [ ] Via-in-pad only where needed (adds cost)
- [ ] Ground pours and reference planes follow the `stackup` ground strategy

### DFM (Design for Manufacturing)
- [ ] All traces/spaces meet fab house minimums
- [ ] All holes meet minimum drill size
- [ ] Annular rings adequate
- [ ] Silkscreen not overlapping pads
- [ ] Component courtyard no overlaps
- [ ] Thermal relief on ground pour connections
- [ ] Fiducial markers (for assembly, 3 minimum)

### Assembly
- [ ] All components have correct footprints
- [ ] Polarity markings visible (caps, diodes, ICs)
- [ ] Reference designators readable
- [ ] Component values on silkscreen (or fab layer)
- [ ] Test points accessible for debug

## Using Konnect for Review

| Check | Tool |
|-------|------|
| Unconnected pins | `find_orphan_items` |
| Shorted nets | `find_shorted_nets` |
| Single-pin nets | `find_single_pin_nets` |
| ERC violations | `run_erc` |
| DRC violations | `get_drc_violations` |
| Decoupling audit | `audit_decoupling(schematic_scope="hierarchy")` for a hierarchy root |
| Connection audit | `audit_connections(schematic_scope="hierarchy")` for a hierarchy root |
| Power rail audit | `audit_power_rails(schematic_scope="hierarchy")` for a hierarchy root |
| BOM health | `check_bom_health(schematic_scope="hierarchy")` for a hierarchy root |
| DFM audit | `audit_manufacturing` |
| Full review | `run_design_review` |
