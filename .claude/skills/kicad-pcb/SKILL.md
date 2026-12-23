---
name: kicad-pcb
description: |
  Workflow skill for KiCAD PCB layout and routing via MCP tools. Triggers on: "layout the board",
  "route traces", "PCB", "place footprints", "copper pour", "board outline", "differential pair",
  "board setup", "track width", "via", "zone", "design rules", "stackup", "silkscreen".
argument-hint: "[layout task]"
---

# KiCAD PCB Layout Workflow

This skill guides Claude to perform PCB layout using Konnect MCP tools.
ALL modifications go through MCP tools — never edit .kicad_pcb files directly.

---

## Prerequisites

PCB layout operations require KiCAD to be running with the board file open. The IPC
connection communicates with the running KiCAD instance in real-time.

Some board-construction and component tools have guarded closed-board paths. IPC-first
tools fall back to the file only when the transport is unreachable and the target board
has not been observed live during this server session. These paths write atomically:
placement preserves pads, graphics, attributes, and models. Every reachable rejection
stays closed instead of racing the editor with a file edit.

`unsafe_file_fallback` is a stop condition. It means Konnect reached this board live
earlier in the current server session but IPC is now unreachable, so the saved file may
be older than lost editor state. Pause mutation work, tell the user that Konnect left
the file unchanged, and ask them to reopen/recover, reconcile, and save the board in
KiCad. A read-only tool taking `board_source` can return the same kind, where nothing
was going to be written: reporting the saved file as current would be the unsafe act.
There, `board_source: "saved"` inspects that snapshot deliberately and says what it
excludes — offer it instead of retrying the default. Continue through live IPC afterward. Preserve the guard: do not retry-loop,
restart Konnect automatically, or edit `.kicad_pcb` directly. If the user confirms a
clean close and an authoritative saved file, they may restart Konnect to deliberately
begin a new closed-board session.

If connection fails:
- Tell the user to open KiCAD and load the project
- The board (.kicad_pcb) must be open in the PCB editor
- KiCAD's IPC API must be enabled (default in KiCAD 8+)

---

## Toolset Loading

Before any PCB work, load the required toolsets:

```
load_toolset('pcb_board')        # board outline, layers, setup, stackup
load_toolset('pcb_components')   # place, move, rotate, flip, align footprints
load_toolset('pcb_routing')      # traces, vias, differential pairs
load_toolset('sch_export')       # update PCB from the saved schematic hierarchy
```

Zones (`pcb_board`: add_zone; `pcb_routing`: add_copper_pour), component/net queries (`pcb_components`: find_component, get_component_list; `pcb_board`: get_board_info), and bulk placement (`pcb_components`: place_component_array, align_components, duplicate_component) are already covered by the toolsets loaded above.

Load additional toolsets as needed:

```
load_toolset('config')           # design rule storage: add_design_rule, list_design_rules
load_toolset('verification')     # run_drc, rules/sizes, check_clearance (explicit anchor/courtyard mode)
load_toolset('pcb_export')       # export_svg, refill_zones, export_specctra_dsn
load_toolset('integration')      # route_specctra_dsn
```

Always call `get_active_toolsets()` first to see what is already loaded.

### References by decision

- Read [`references/board-decisions.md`](references/board-decisions.md) before
  placement or `add_layer`: the board class, the layer-count rule and the
  ground strategy.
- Read [`references/layout-physics.md`](references/layout-physics.md) after DRC
  is clean and before any manufacturing handoff: the layout-physics gate.
- Read [`references/layer-reference.md`](references/layer-reference.md) when
  selecting a copper, fabrication, user, or mechanical layer or deciding which
  side owns an item.
- Read [`references/trace-width-table.md`](references/trace-width-table.md) when
  sizing a current-carrying trace, via, or controlled-impedance route. It defines
  the required calculation inputs and acceptance record; it is not a lookup table.
- Read [`references/design-rules.md`](references/design-rules.md) when creating
  netclasses, configuring project constraints, or adjudicating DRC results.

---

## Layout Order

Follow this sequence for a clean PCB workflow. Read the project's
`design-intake.md` first (see the `konnect` skill). If a tool refuses or cannot
represent the outline, a footprint, a net or a rule, follow the `konnect`
skill's "When a tool refuses or cannot represent the design": stop and report;
do not reshape the design to suit the tool.

1. **Board decisions** — decide and record the layer count and ground strategy
   with [`references/board-decisions.md`](references/board-decisions.md) before
   anything is placed; add inner layers with `add_layer` if it says 4.
2. **Board outline** — `set_board_size` or draw Edge.Cuts geometry. `set_board_size`
   replaces an outline drawn with lines, and refuses when Edge.Cuts also holds arcs or a
   cut-out. `add_board_outline` appends, so delete the old outline with `delete_graphics`
   first — a second outline without it leaves two overlapping outlines and a DRC failure.
3. **Update from schematic** — call `update_pcb_from_schematic` first with
   `dry_run: true`. Review `status`, `coverage`, `diagnostics`, and staged positions.
   Apply only with `dry_run: false` and the exact returned
   `expected_plan_revision` value. The saved schematic hierarchy must be closed in the
   schematic editor, and the target board must be open in KiCad. A conflict is
   non-mutating; resolve it and rerun the dry run. A diagnostic about a library
   footprint names that footprint and every part that needs it: when the footprint
   cannot be placed (custom-shape pads are not supported), assign those parts a
   footprint without them; when the schematic connects a pad the footprint does not
   have, fix the symbol or the footprint choice. A part the dry run lists among its
   kept footprints keeps the board's footprint; to take the schematic's, run the
   dry run and the apply with `differing_footprints: "replace"`, and only when the
   user asked for it. A successful apply is one KiCad
   undo entry, so Ctrl-Z reverses the whole update.
4. **Place components** — through the bounded placement loop below
5. **Placement checkpoint** — accepted by the user before any routing call
   (see "Placement checkpoint" below)
6. **Reference plane** — on a 4-layer board, the `In1.Cu` GND zone with
   `add_zone`, then `refill_zones`, so routes are laid over the plane they
   reference. A 2-layer board that will be autorouted gets no zone yet
7. **Critical nets** — routed by hand, locked by the user and saved (see
   "Critical nets first" under Routing)
8. **The rest of the nets** — autorouted only where the board allows it,
   otherwise by hand
9. **Remaining pours** — the 2-layer `B.Cu` GND pour, `In2.Cu` power pours and
   any fill, as the recorded strategy says, then `refill_zones`
10. **Save and DRC** — `save_project`, then `run_drc` on the saved board
11. **Layout-physics gate** — [`references/layout-physics.md`](references/layout-physics.md);
    DRC cannot replace it. Save after any fix and re-run from step 10

If `stackup` is missing or a `hypothesis`, the board decision and the pour plan
are `INCOMPLETE`; name the field rather than assuming a ground pour on every
layer.

---

## Placement

### Strategy

- Group components by functional block (power, digital, analog, connectors)
- Place ICs first, then their associated passives
- Decoupling caps: minimise the loop from the cap pads through the IC pin and
  its return via; follow the datasheet layout. Distance alone is not acceptance
- Cable/EMI filter caps: on the connector's own pins, and judged against that
  connector rather than the nearest IC
- Connectors: at board edges, accessible for cables
- High-frequency components: minimize trace lengths between them
- Thermal considerations: power components away from sensitive analog

### Placement Tools

| Tool                      | Use Case                                    |
|---------------------------|---------------------------------------------|
| `place_component`         | Position a single footprint at x,y          |
| `move_component`          | Relocate an existing footprint              |
| `rotate_component`        | Rotate footprint (0/90/180/270)             |
| `flip_component`          | Move a footprint to the other side (`F.Cu`/`B.Cu`) |
| `set_placed_footprint_models` | Inspect or edit exact indexed 3D-model entries on a live placed footprint |
| `align_components`        | Align multiple components (top/bottom/left/right/center) |
| `place_component_array`   | Grid placement for repeated elements        |
| `update_footprints_from_library` | Refresh placed footprints from their libraries (live board only) |

### Closed boards and flipping

`move_component`, `rotate_component` and `flip_component` use KiCad when it
holds the board. When no running KiCad holds it, they edit the closed board
file as KiCad would and report `source: "file"` with a `fallback_reason` and
`warning`; the position, rotation or layer they return is read back from the
file. They write only if the file is unchanged since it was read, so a
`conflict` means someone else saved the board: read it again and retry.

- **Flip** names the side the footprint should end up on (`F.Cu` or
  `B.Cu`); one already there is left alone with `changed: false`. It flips
  about the footprint's own position. On a live board it needs KiCad 10.0.6
  or newer and refuses an older KiCad rather than editing the file under it.
- On a closed board, inner copper moves to the layer facing it in the
  board's stack (`In1.Cu` to `In6.Cu` on 8 copper layers).
- **Refused on a closed board:** a footprint with items on inner copper the
  board does not have or with `private_layers`, and anything else the file
  edit does not cover. Each refusal names what it found and leaves the file
  untouched; flip those footprints in KiCad.
- **Locked footprints** are refused as `plan_blocked` on a closed board as
  on a live one, even a flip to the side a footprint is already on. Unlock
  them in KiCad first.
- 3D models keep their offsets and rotations; KiCad does the same.

### Live edits that would drop data

On a board open in KiCad, `move_component`, `rotate_component`,
`set_component_placements`, `align_components`, `edit_component`,
`edit_board_footprint_graphic` and `set_placed_footprint_models` send the
whole footprint back to KiCad, whose API cannot carry everything a footprint
holds. When the saved board shows a component class or groups inside the
footprint, or, before KiCad 10.0.8, a units block, they refuse with
`plan_blocked`, name what would be lost, and change nothing.
`repair_corrupted_footprints` reports the same as `instance_data_not_carried`.
Make those edits in KiCad itself; the first three also edit the saved file
once the board is closed in KiCad. The check reads the saved board, so save
the board first after adding a component class in KiCad.

### Refreshing footprints from their libraries

KiCad's DRC reports a placed footprint that no longer matches its library
as `lib_footprint_mismatch`. `update_footprints_from_library` refreshes it
as KiCad's own Tools > Update Footprints from Library does. It needs the
board open in KiCad and never edits the file.

1. **Dry run** (the default): it plans and returns `plan_revision`. Each
   entry in `changes` lists its `changed_domains` (`pads`, `graphics`,
   `text`, `attributes`, `metadata`, `overrides`, `models`), the
   `pads_added` and `pads_removed`, and `nets_dropped`: the nets of removed
   pads, which lose their connection. Narrow it with `references` or
   `library_ids`.
2. **Apply** with `dry_run: false` and that `expected_plan_revision`. It
   re-plans and answers `conflict` with `stale_plan_revision`, changing
   nothing, if a selected footprint, its library file or the saved board
   changed in between: run a new dry run. Otherwise it is one KiCad
   commit, and one undo in KiCad reverses it.
3. **Save the board in KiCad**, then re-run DRC.

| Kept from the placed footprint | Taken from the library |
|---|---|
| Position, rotation, side, lock, ids, group | Pads and drawings |
| Reference text; the value, unless it was just the footprint's name | Description and keywords; fields the footprint lacks |
| Each text's and field's content and style; texts and fields the library lacks | Mounting style and allow-solder-mask-bridges |
| Matched pads' nets and pin data | Clearance and mask/paste overrides |
| Board-only, exclude-from-position-files, exclude-from-BOM, DNP | 3D models |
| Schematic link | Net ties and private layers |

A dry run is a `conflict` when a footprint cannot be refreshed here; its
diagnostic says why, and the others are still listed. The library may
hold something KiCad's API cannot carry (`unsupported_library_footprint`,
for example a group, or pad fabrication properties on KiCad older than
10.0.7), or the saved board may show a component class, or, before
KiCad 10.0.8, a units block, that the refresh would drop
(`instance_data_not_carried`). Refresh those in KiCad itself.

### Bounded AI-directed placement loop

Load `load_toolset('sch_analysis')`, `load_toolset('placement')`, and
`load_toolset('verification')`. Complete placement through this ordered loop; a
proposed coordinate or a successful tool call is not evidence that the requested
board now has the intended placement:

1. **Recover intent and name the scope.** Read the schematic, connectivity, and
   current board. Identify the functional reason for each move and list the exact
   footprint references that may move. Do not infer a capacitor-to-IC relationship
   from GND alone; use **score_placement.decoupling_associations** as supporting
   evidence and treat **unproven_decoupling_caps** as unresolved intent.
2. **Build the held set.** Include every caller-identified intentional
   placement. A diagnostic `auto_place_from_schematic` dry-run reports saved-board
   lock records in its **held** list; accept those only when that saved file is
   known current. `get_component_list` does not expose lock state, so if neither
   current saved evidence nor the caller establishes the KiCad-locked references,
   report `BLOCKED` and ask the caller to confirm them. Never send a held
   reference to `move_component` or `rotate_component`.
3. **Plan a small explicit batch.** Prefer one functional group and the fewest
   references needed to test the improvement. `auto_place_from_schematic` is a
   deprecated diagnostic planner only: its plan is always blocked from apply.
   `refine_placement_force_directed` is also deprecated; do not weaken its gates
   or apply a score tie. Make a justified score-neutral change with explicit
   moves instead.
4. **Apply only the named moves.** Use `move_component` and
   `rotate_component`; do not turn a diagnostic whole-board plan into an
   autonomous bulk mutation.
5. **Read back the exact requested live board.** After every batch, call
   `get_component_list` for that board and verify each requested reference's
   observed position, rotation, and layer. Call `get_board_info` and require
   `source: "ipc"` before treating this as live-board proof (`score_placement`
   names the same live authority **source: "live_ipc"**). A saved-file or CLI
   observation may support a separate check, but report it as saved/CLI evidence
   and do not present it as live IPC readback.
6. **Validate the observed result.** Re-run `score_placement` and KiCad DRC.
   Check the score's hard failures, outline status, deductions, associations,
   and evidence source—not only its numeric score. Continue with another small
   batch only when the observed result justifies it.
7. **Finish with evidence or `BLOCKED`.** Report the exact moved and held
   references, observed live positions, source for each check, score/DRC result,
   and remaining findings. Report `BLOCKED` when live source authority,
   functional intent, containment, or another required fact cannot be proved;
   never fill an evidence gap with a guessed coordinate or a request value.

Completion requires live readback of every applied move plus placement and DRC
results from the resulting board. A diagnostic plan, a saved-file snapshot, or
an unproved outline is not completion evidence.

### Placement checkpoint

No routing call until the user accepts the placement. Give them this evidence
from the current board:

1. **Render** — `get_board_2d_view`, plus `export_svg` of `Edge.Cuts`,
   `F.CrtYd` and `B.CrtYd` when courtyards need to be visible; the render is a
   top view and does not show them.
2. **Score** — `score_placement` with no hard failures. On a non-rectangular
   outline, `outline_unproven` is not a pass: use DRC and the render, and
   report containment as `BLOCKED`. `needs_evidence` passes only once each
   listed overhang has its evidence attached (the module's integration
   drawing, the connector's board-edge datum, measurements of the board).
3. **Courtyards** — `check_clearance` with `mode: "courtyard"` for close
   same-side pairs the score does not cover.
4. **Edge and connector access** — every connector's mating face points off
   the board edge, or through the enclosure opening the intake `mechanical`
   field names, with room for the plug.
5. **Keepouts** — the RF module's antenna keepout from its datasheet,
   mounting-hole clearances and `mechanical` keepouts, each measured. No
   Konnect tool creates a rule area; the user may draw one in KiCad, but it
   blocks Specctra export (see Routing).
6. **Acceptance** — the user accepts, and the acceptance is recorded in the
   **placement checkpoint** record of `design-intake.md`. Any later move
   reopens the checkpoint.

If `mechanical` is missing or a `hypothesis`, the checkpoint is `INCOMPLETE`
and names that field.

### Placement diagnostics and planners

- `score_placement` reports a 0-100 score with named deductions. Hard failures
  (courtyard collisions KiCad's DRC reports, copper outside a proven outline or
  too near its edge) decide the verdict regardless of the number, and a board
  with no outline can never pass. It needs `kicad-cli`. Bounding-box overlaps
  KiCad clears are only `courtyard_candidates`; a courtyard past the edge with
  its copper inside is `needs_evidence`, not a failure.
  **decoupling_associations** names the non-ground, bounded-fanout evidence used
  for cap-to-IC distance checks; **unproven_decoupling_caps** identifies caps the
  scorer deliberately did not guess about. `interface_filter_caps` lists caps
  within their family limit of a connector carrying every one of their nets;
  do not drag those cable-filtering parts toward an IC.
- Outside-outline and connector-edge evidence applies only to a provably
  axis-aligned rectangular outline (`outline_shape: "rectangular"`). Treat
  `outline_unproven` like `outline_missing`, not like `pass`; validate a
  non-rectangular board's real fit with KiCad DRC and report `BLOCKED` for the
  unavailable containment proof.
- `auto_place_from_schematic` returns a deterministic net-clustered starting
  plan for diagnosis. It never writes: `dry_run: false` returns structured
  **plan_blocked**.
- `refine_placement_force_directed` is deprecated. Its global-net spring model
  can pull a part toward every footprint sharing a board-wide rail. Dry-run may
  explain its plan, but blocked, non-improving, and score-tied plans do not
  apply; use bounded explicit moves instead.
- `place_decoupling_caps` plans a row beside an IC from exact caller-given
  `capacitor_references` (never net-inferred). It refuses an out-of-bounds,
  non-improving, or containment-unproven plan.
- `plan_bga_fanout` detects pitch from the pad grid; apply executes as one
  KiCad undo commit over live IPC.

### Placement Tips

- Use mm coordinates (KiCAD default for PCB)
- Standard grid: 0.5mm for placement, 0.25mm for fine adjustment
- Check component courtyard overlaps after placement
- Reference designator text: F.SilkS layer, 1mm height default

---

## Routing

Before choosing trace approach points, call `get_component_pads` for the
participating footprints. Use its returned board-space position, effective
rotation, shape, size, drill, and per-copper-layer geometry; do not estimate
copper extent from package family or a different pad in the footprint. A null
geometry field is unavailable evidence, not a zero-size pad.

### Critical nets first

Route these by hand before anything else: regulator hot loops and switch
nodes, power paths, differential pairs, clocks, crystals and RF feeds. Use
`route_trace`, `route_pad_to_pad`, `route_differential_pair` and `add_via`,
with straight segments and through vias only; a routed arc blocks Specctra
export. Then:

1. Ask the user to lock those tracks and vias in KiCad; no Konnect tool locks
   them. `modify_trace` and `delete_trace` refuse a locked track, and
   `delete_via` and `modify_via` a locked via (`plan_blocked`), so a later fix
   needs the user to unlock it first.
2. Save the board with `save_project`.

### The rest of the nets

The autorouter only finishes what the critical nets leave.
`export_specctra_dsn` refuses a board with any rule area (on the board or in
a footprint), a routed arc, or unlocked routing. It refuses a copper zone
except on a plane layer.

- **2 layers:** `export_specctra_dsn`, `route_specctra_dsn`,
  `plan_specctra_ses_import`, then `apply_specctra_ses`. Add the `B.Cu` GND
  pour afterwards. Pour-after-routing here is a tool constraint, not a design
  rule.
- **4 layers with the `In1.Cu` GND plane:** the same four tools. The export
  writes `In1.Cu` as a plane, so the autorouter keeps every other net off it.
  1. `In1.Cu` must be typed `power` in KiCad's Board Setup. No Konnect tool
     sets a layer type, so ask the user to set it. The export refuses a
     `power` layer with no zone.
  2. The `In1.Cu` GND zone exists, from the placement checkpoint.
  3. Each SMD pad on GND needs a via to the plane: place one beside the pad
     with `add_via`, about 1.4 mm away, and ask the user to lock it in KiCad.
     The autorouter adds the pad-to-via track. Without the via, the pad stays
     unconnected. Through-hole GND pins reach the plane by themselves.
  4. Leave the `In2.Cu` pours until after routing; the export refuses a zone
     on a signal layer.
  5. After `apply_specctra_ses`, run `refill_zones`, then save.
- **Any rule area:** the autorouter would route through it. Route the rest by
  hand, or ask the user to route it in KiCad, and report this tool limit.

### Routing Tools

| Tool                      | Use Case                                    |
|---------------------------|---------------------------------------------|
| `route_pad_to_pad`        | Direct connection, auto L-bend routing      |
| `route_trace`             | Manual segment-by-segment routing           |
| `route_differential_pair` | Constant-gap parallel pair segment (no length matching) |
| `add_via`                 | Layer transition                            |
| `delete_via`              | Remove a via by UUID; lists the tracks it leaves dangling |
| `modify_via`              | Move or resize a via by UUID; centre track ends follow a move; run DRC after |
| `create_netclass`         | Define width/clearance rules for net groups |

### route_pad_to_pad

The primary routing tool. Looks up both pad positions on the board and lays an
L-shaped trace between them.

```
route_pad_to_pad(board, net_name, ref1, pad1, ref2, pad2, layer?, width?)
```

- Emits one segment when the pads already share an X or Y, two otherwise
- Specify the width in mm from the accepted project netclass or sizing record.
- Routes entirely on `layer` (default `F.Cu`) — it does not add a via. To
  change layer mid-route, place the via yourself with `add_via` and route each
  side separately

### route_trace

One straight segment between two explicit points, for when you want to control
the path yourself.

```
route_trace(board, net_name, layer, x1, y1, x2, y2, width?)
```

- Use when auto-routing creates suboptimal paths
- There is no waypoint list: call it once per segment to build a polyline
- Coordinates are board-space mm

### route_differential_pair

For differential signals (USB, HDMI, Ethernet, LVDS).

```
route_differential_pair(board, net_pos, net_neg, x1, y1, x2, y2, gap?, layer?, width?)
```

- Lays two straight traces parallel to the given line, offset `(gap + width)/2`
  either side, so spacing is constant along the segment
- Not a length-matching router: it adds no serpentine tuning, and equal length
  only follows from the two traces being parallel segments. Skew introduced
  before or after this call is yours to correct: measure each leg's length
  and check the skew against the interface's budget separately, then tune by
  hand
- Common pairs: USB_D+/USB_D-, LVDS_P/LVDS_N

### Netclasses

Define routing rules for groups of nets:

```
create_netclass(board, name, trace_width?, clearance?, via_drill?, via_diameter?)
```

The class is written to the project's `.kicad_pro` file, which is where KiCad
has kept netclasses since v7 — the board file is not modified.

Before creating or updating a class, read `get_netclasses` and the applicable
design-rule/trace-sizing references. Derive width, clearance, gap, drill, and
diameter from the selected fabrication contract, stackup, and electrical
calculation. Read the classes back after the write and confirm every special net
resolves through the intended class. This gate reads the `fab` and `stackup`
fields of the project's `design-intake.md`; if either is missing or a
`hypothesis`, the rule is `INCOMPLETE` and the report names that field.

### Pre-defined sizes

Netclass width is the default. The Track/Via dropdowns are a separate palette
in the sibling `.kicad_pro`. Fill them with `set_predefined_sizes` so `W` /
`Shift+W` can step through extra widths without changing netclasses:

The values below show call syntax only; they are not engineering recommendations.
Replace every value with one from the accepted project sizing record, derived
from the current fabrication contract, stackup, and electrical requirements
(the `fab` and `stackup` fields of `design-intake.md`). If that evidence is
unavailable, report the sizing task as `INCOMPLETE`, naming the missing field,
instead of reusing these illustrative values.

```
set_predefined_sizes(board, track_widths=[0.2, 0.5, 0.8],
    via_dimensions=[{diameter:0.6, drill:0.3}, {diameter:0.8, drill:0.4}])
```

A leading 0 mm / 0,0 via is always kept as “use netclass values”. These sizes
are not DRC limits. KiCad reads the list on next project open.

---

## Copper Pour

Zone tools live in the `pcb_board` toolset.

### add_zone

Creates a copper pour area (polygon fill).

```
add_zone(board, net_name, layer, points, clearance?, min_width?,
         name?, priority?, pad_connection?)
```

- Net and layers follow the ground and reference-plane strategy recorded in
  `stackup`; there is no default net or layer pair
- `layer` must be a copper layer the board has, by its canonical name; any
  other layer is refused
- `points` is the outline polygon; define it slightly inside the board edge
  (0.5mm inset)
- `priority` defaults to 0; the higher priority wins where two pours overlap
- `pad_connection` is `solid` | `thermal` | `none`, defaulting to `thermal`
  as KiCad does
- With KiCad running on this board the zone is created over IPC and refilled
  for you, so it appears at once and is in KiCad's undo stack. Without a live
  KiCad it goes into the file instead, and the result says so (`source: file`)
  and carries a `warning` describing the process-local evidence and cold-start
  limitation. A board observed live earlier in this server session fails with
  `unsafe_file_fallback` instead of writing the file.

### refill_zones

**Must call `refill_zones` after any change that affects copper pour:**
- After adding/moving components
- After routing new traces
- After modifying zone outlines
- After changing design rules

Zones do not auto-update — stale fills cause DRC errors.

### Zone Tips

- Which layers carry a ground pour follows the recorded `stackup` ground
  strategy from `references/board-decisions.md`, not a habit
- Leave spoke thermal reliefs for through-hole pads (easier soldering)
- Keepouts are KiCad rule areas the user draws; no Konnect tool creates one,
  and one blocks Specctra export
- Zone clearance typically 0.3-0.5mm from traces

---

## Layers

Layer names and uses are in
[`references/layer-reference.md`](references/layer-reference.md). The layer
count and each copper layer's role come from the recorded board decision, not
from board complexity. The board outline must be on `Edge.Cuts`.

---

## Design Rule Check

After completing layout, save the board and run DRC; it checks the saved file:

```
run_drc()
```

A clean DRC is not completion. Run the layout-physics gate in
[`references/layout-physics.md`](references/layout-physics.md) next.

Common DRC errors and fixes:
- **Clearance violation**: move trace or component further apart
- **Unconnected net**: route missing connection
- **Track too close to edge**: move inward from board outline
- **Courtyard overlap**: increase spacing between components
- **Zone fill error**: run `refill_zones`
- **Library mismatch** (`lib_footprint_mismatch`): refresh the footprint
  with `update_footprints_from_library`

### Read `owner` before deciding on a board-edge violation

Every violation item carries `owner` and `ownership_status`. Read them before
choosing a fix — `"Circle of J1 on Edge.Cuts"` reads identically whether that
geometry is the board outline or a cutout the footprint carries itself.

- `owner.kind: "board"` — the item is the board's own geometry. Move the
  offending copper inward, or change the outline.
- `owner.kind: "footprint"` — the geometry belongs to that footprint
  (`owner.reference` names it), typically a connector's locking-peg cutout. It
  is still real fabrication geometry and the violation is still real, but the
  pad and the cutout move together, so **repositioning the component cannot fix
  it**. Review the footprint definition or the rule instead.
- `ownership_status` other than `"resolved"` (`"uuid_missing"`,
  `"not_found"`) — ownership is unknown, and `owner` is `null`. Do not assume
  the board owns it; corroborate first. `list_board_footprint_graphics` lists
  the artwork a suspected footprint carries, with layers and UUIDs to compare
  against the violation, or inspect the footprint in KiCad.

---

## Rules

1. **Never edit .kicad_pcb directly** — all changes go through MCP tools
2. **Always verify placement after moves** — components may snap to unexpected positions
3. **Board outline first** — define the physical boundary before placing anything
4. **Refill zones after changes** — stale zone fills cause phantom DRC errors
5. **Check DRC, then the layout-physics gate** — run `run_drc()`, resolve all
   errors, then pass `references/layout-physics.md`
6. **Use netclasses for consistency** — define track widths per net type, not per trace
7. **KiCAD normally must be running** — use guarded closed-board paths only when a
   tool explicitly offers them. Treat `unsafe_file_fallback` as a human recovery
   boundary; other PCB edits still require the live IPC connection.
8. **Save frequently** — call `save_project` after major operations
9. **Load toolsets first** — check `get_active_toolsets()` and load what you need
10. **Board decisions before placement, the plane before routing** — follow
    the recorded ground strategy (`references/board-decisions.md`). A 4-layer
    board gets its `In1.Cu` GND plane before routing; a 2-layer board that is
    autorouted gets its `B.Cu` pour after, because a zone blocks Specctra export
11. **Never reshape the design to suit a tool** — on a refusal, stop and report
    (see the `konnect` skill)
12. **Placement checkpoint before routing, critical nets before the rest** —
    the user accepts placement first; critical nets are hand-routed and locked
    before any autorouting
