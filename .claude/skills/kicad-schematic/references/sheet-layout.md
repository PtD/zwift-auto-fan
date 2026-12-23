# Sheet Layout and Readability

Read this before placing parts on a new sheet, before moving a block, and
before accepting a sheet. Work one sheet file at a time: a sheet placed more
than once gets one plan, one render and one report.

## Block plan

Start from the `scope` field of `design-intake.md` (functional blocks and
interfaces). If `scope` is missing or a `hypothesis`, the plan and the sheet's
result are `INCOMPLETE`, naming `scope`. Write one plan per sheet file in the
record's **sheet plans** table, before placing anything:

| Sheet | Page size | Block | Members | Nets in | Nets out | Power | Flow position |
|---|---|---|---|---|---|---|---|
| `power.kicad_sch` | A4 | LDO | U2, C3, C4 | VBUS | +3V3 | VBUS, GND | 1 of 2, left |

- **Members** name units where a part is split, for example `U1A` in one
  block and `U1B` in another.
- **Nets in, out and power** are the nets that cross the block's edge. Every
  other net of the block stays inside it.
- **Flow position** places the block in the signal flow. By default inputs
  and connectors sit on the left, outputs on the right, supplies at the top,
  and the flow runs left to right.
- A one-block sheet needs one row. Keep the plan no longer than the circuit.

## Wiring inside a block and at its edge

- Inside a block, wire local passive networks to the pins they serve with
  `connect_pins` or `add_wire`: pull-ups, dividers, RC and LC filters,
  crystal load capacitors, LED resistors and feedback networks. The wiring
  shows how the circuit works; a label pair hides it.
- Use a net label only where a net crosses the block's edge, for a bus, or
  for a hierarchical or global interface. Bus and sheet-interface rules are
  tracked in #479.
- Power rails keep the skill's power-symbol rule.

## Spacing between blocks

- Keep a clear channel between blocks, wide enough for the widest edge label
  and its stub.
- Keep every symbol, wire and label on the 1.27 mm grid.
- Leave room so that no label, Reference or Value text reaches another item.

The render decides whether the spacing is enough, not a millimetre figure.

## Readability gate

Run these in order on the saved file. A skipped step makes the sheet
`INCOMPLETE`.

1. `save_project`. The checks read the saved file.
2. `check_schematic_overlaps` (`sch_analysis`). It compares symbol drawing and
   pin boxes, and flags two labels of different nets on the same point. It
   does not see label, field or free text. Pass: no overlaps. Every reference
   in `bounds_unresolved`, and every overlap whose detection is
   `origin_fallback`, is checked in the render and named in the report;
   otherwise the overlap result is `INCOMPLETE`.
3. Page boundary. Take the page width and height in mm from the
   `create_schematic` or `set_schematic_page` response (`sch_hierarchy`). No
   read-only tool reports them; without that response, set the planned size
   with `set_schematic_page` or report the page-boundary result `INCOMPLETE`.
   Then confirm that the `bounding_box` from `get_schematic_layout`
   (`sch_batch`) and every wire end and label anchor lie inside the page. If
   anything lies outside, grow the page or split the sheet. Never leave
   content off the page: it still exports and still nets up.
4. `render_schematic_png` with `inline: true`. Look at the image for:
   - label, field and free-text overlaps, which only the render shows;
   - text running past the page frame or into the title block;
   - wires passing through symbols or along pin rows;
   - whether each block reads as a group and the signal flow is clear.
5. Write the acceptance report below. Fix each finding and repeat the gate,
   or waive it with a reason.

### Acceptance report

```markdown
Sheet: <file> — page <size, width × height mm>
Overlaps: <none | list>; unresolved bounds: <none | refs, checked in render>
Page boundary: <inside | outside: items, action taken>
Render: <PNG path>; inspected for labels, fields, free text, wires, grouping, flow
Findings: <each: fixed | waived, with reason>
Verdict: ACCEPTED | INCOMPLETE (<missing evidence>)
```

`ACCEPTED` needs every step run, no unexplained overlap, all content inside
the page, and a render that was actually inspected.

## Moving a block

1. `save_project`, then record `get_component_nets` for every member and for
   each partner pin on the block's edge nets (`get_net_components` lists
   them).
2. Move the block with `move_region` (`sch_components`; it selects units by
   their origin, so name the units in the box) or
   `bulk_move_schematic_components` (`sch_batch`; it moves every unit of each
   reference). Never use `move_schematic_component` for a block: it leaves the
   wires behind. Both group moves carry the wiring inside the group and are
   refused if the move would join another net.
3. Every connection listed in `connections_broken` is rewired by hand, one at
   a time, and checked before the next.
4. `save_project` and record the nets again. Compare which pins share a net,
   not the net names: KiCad may rename an unnamed net. Any change in pin
   membership is a defect to fix before going on.
5. Run `find_shorted_nets` and `run_erc`, then repeat the readability gate.

Moving a block to another sheet, including splitting a sheet that will not
fit, changes how its local labels connect. Give its edge nets hierarchical
labels and make the same before-and-after comparison.
