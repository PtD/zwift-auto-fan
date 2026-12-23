# Layout-Physics Gate

DRC proves the board meets its rules. It does not prove that return currents
have a path, that a regulator's hot loop is small, or that a trace carries its
current. Run this gate after DRC is clean, the zones are refilled and the
board is saved, and before any manufacturing handoff. DRC must pass first; it
cannot replace this gate.

The gate reads the `rails`, `stackup`, `fab`, `assembly`, `test` and
`compliance` fields of the project's `design-intake.md` (the `konnect` skill's
design intake record) and the **board decisions** record from
[`board-decisions.md`](board-decisions.md). A row whose input field is missing
or a `hypothesis` is `INCOMPLETE` and names that field.

## Verdicts

Give every row one verdict:

- `PASS`: the evidence shows the check holds;
- `FAIL`: the evidence shows it does not;
- `N/A`: the row does not apply, with the reason from the *applies when*
  column;
- `INCOMPLETE`: a required input or piece of evidence is missing.

The gate passes only when no row is `FAIL` or `INCOMPLETE`. The user accepts
the result. Record each row and its evidence in the **layout physics** record
of `design-intake.md`. A later copper change reopens the gate.

## Applicability matrix

The matrix covers the board class only. Anything outside it (creepage,
isolation, discrete RF, precision analog) stops at the board-class check in
`board-decisions.md`.

| Check | Applies when | Evidence | Pass when |
|---|---|---|---|
| Reference-plane continuity | always | `export_svg` of the reference layer under the fast nets; `query_traces` with `layer: "In1.Cu"` on a 4-layer board | No fast net crosses a gap or split in its reference; `In1.Cu` has no tracks; every fast net's layer change has a GND via beside its signal via |
| Decoupling current loop | an IC has decoupling caps | `get_component_pads` and `query_traces` for the cap, the pin it serves and their GND vias | Each cap sits beside the pin it serves, its GND pad has its own via, and the loop follows the datasheet layout. Distance alone is not a pass |
| Switching-regulator hot loop | a switching regulator | The datasheet's layout figure (cite document, revision and page) beside an `export_svg` of the same area | Input cap, switch and return loop match the figure; switch-node copper is no larger than the figure's; feedback routes away from the switch node |
| Thermal path | an exposed pad, or a part with a stated dissipation | Datasheet thermal guidance; pad vias and copper area from the board | Vias and copper area meet the datasheet's guidance for the stated dissipation |
| Current capacity | intake `rails` gives a current | The acceptance record from [`trace-width-table.md`](trace-width-table.md) (width, vias, temperature rise, voltage drop) and the widths `query_traces` reports on that net | No segment on the path is narrower than the accepted width; via count meets the record |
| Differential-pair geometry | USB 2.0 High Speed | Width and gap solved from `get_board_stackup` per [`trace-width-table.md`](trace-width-table.md); each leg's length summed from its `query_traces` segments | Width and gap match the solution; skew is inside the interface budget; the reference is continuous under the whole pair; no stubs. A stackup with unspecified dielectric values in its `findings` is `INCOMPLETE` |
| Antenna keepout | a pre-certified RF module | Module datasheet keepout and placement; `export_svg` of every copper layer in the keepout | No copper in the keepout on any layer, planes included; the module sits where its datasheet places it |
| Board-edge emissions | 4 layers, or a `compliance` emissions target | `export_svg` of the outer layers with `Edge.Cuts` | Fast nets and switch nodes are kept back from the edge; any edge stitching is recorded |
| Ground stitching | more than one GND copper area | `export_svg` of the GND layers; via positions | The GND areas are joined by stitching vias; no isolated copper islands remain |
| Via-in-pad | a via inside an SMD signal pad (vias in exposed or thermal pads follow [`land-patterns.md`](../../kicad-library/references/land-patterns.md#vias-in-thermal-pads)) | Intake `fab` and `assembly`; for thermal pads, the land-pattern source record | Signal pad: the record orders filled-and-capped vias, otherwise `FAIL`. Thermal pad: the recorded treatment is in the `fab` capability and paste keeps clear of open vias |
| Test access | intake `test` names a test or programming method | The named nets' test points or pads, and their side | Every named net is reachable on the stated side |
| Crystal layout | a crystal or resonator | `get_component_pads` and `query_traces` for the crystal and its load caps | Crystal and load caps sit beside the IC pins; traces are short; no other signal runs on the adjacent layer under them |

`get_board_2d_view` renders the board from the top as a 3-D view and cannot
select layers; use `export_svg` for layer evidence.
