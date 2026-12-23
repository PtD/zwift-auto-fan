# Land Patterns, Solder Paste and Solder Mask

Read this before you choose, verify or draw a footprint, and before any
footprint with an exposed or thermal pad. It reads the `fab` and `assembly`
fields of the project's `design-intake.md` (the `konnect` skill's
`references/design-intake.md`). If a field this file needs is missing or a
`hypothesis`, the footprint's acceptance is `INCOMPLETE` and names that field.

The physical pin-map acceptance contract in `SKILL.md` is unchanged and still
applies to every footprint. This file adds where pad geometry comes from and
how paste, mask and thermal-pad vias are drawn.

## Source order and record

**Authority** decides the pad geometry. Use the first one that exists:

1. The manufacturer's recommended land pattern for the exact MPN and package
   suffix (datasheet or package drawing, with document, revision and page).
2. An IPC-7351 calculation at a stated density level (least, nominal or most
   material), from the package's datasheet dimensions and tolerances. State
   the density level and the inputs.

**Construction** is a separate step. Reuse the exact-package KiCad library
footprint when it is verified against the authority (next section);
otherwise draw the footprint from the authority with `create_footprint`.

A KiCad library footprint is never the authority. When the manufacturer gives
no land pattern, the authority is IPC-7351, not the closest KiCad footprint.
When the KiCad footprint differs from the authority, draw from the authority
and record the difference.

### Land-pattern source record

Keep this record beside the physical pin-map record. A footprint without it
is not accepted.

| Item | What to record |
|---|---|
| Authority | Manufacturer document, revision and page; or IPC-7351 with density level and inputs (body, lead and tolerance dimensions) |
| Construction | KiCad library ID and the KiCad version it came from; or "drawn" with the footprint path |
| Deviations | Every difference from the authority, and why |
| Paste | Per exposed or thermal pad: aperture layout and coverage, with its source; any reduced aperture on other pads |
| Mask | Defined by mask or by copper, per pad group; strip width checked against `fab`; any merged opening |
| Vias | Thermal-pad vias: count, drill, pitch, and tented, plugged or filled and capped, with its source |

## Verifying an existing KiCad footprint

Prefer a verified exact-package KiCad library footprint over a newly drawn
one: it has been reviewed by many users, and it carries courtyard, fab and
silkscreen work you would otherwise redo. A footprint found by
`search_footprints` counts as **verified** only when all of these hold:

1. **Exact package.** Body size, pitch, lead count, exposed-pad size and the
   variant suffix match the authority. A footprint without the exposed pad,
   with a different exposed-pad size, or a `ThermalVias` variant the part does
   not call for is a different package.
2. **Every pad.** `get_footprint_info(include_pads=true)` returns each pad's
   number, position, size, shape, drill and layers. Each matches the
   authority within a tolerance you state (for example 0.01 mm), and the
   comparison is recorded pad by pad.
3. **Pin map.** The physical pin-map acceptance contract passes, including
   the render in step 3 of its acceptance procedure.
4. **Paste and mask.** The pads meet the rules below. An exposed pad on
   `F.Paste` with no split apertures fails unless the manufacturer calls for
   full paste.
5. **Courtyard.** The footprint has an `F.CrtYd` outline.

If any check fails, draw the footprint from the authority instead. Never edit
a KiCad library footprint in place; KiCad overwrites its libraries on update.

A footprint already placed on a board keeps its own copy. After a library
footprint changes, refresh placed copies with
`update_footprints_from_library`; it takes pads and paste and mask overrides
from the library.

## Paste and mask

No Konnect tool writes a pad's or footprint's paste or mask margins, and
`get_footprint_info` does not report them. Draw every paste and mask opening
that differs from the pad as its own unnumbered pad, so it is visible on
read-back. `create_footprint` refuses a numbered pad with no copper layer; an
unnumbered pad (`"number": ""`) on `F.Paste` or `F.Mask` alone is accepted.

The board's own solder mask expansion (KiCad Board Setup) applies to every
pad. Confirm it matches the `fab` capability before relying on the openings
below.

### Exposed and thermal pads

- The copper pad leaves out `F.Paste`: give it `layers: ["F.Cu", "F.Mask"]`.
  The SMD default, `F.Cu F.Mask F.Paste`, prints paste over the whole pad,
  which floats the part and bridges its leads.
- Add the paste as unnumbered `F.Paste`-only pads, a grid of windows inside
  the copper pad.
- Coverage and window layout follow the manufacturer's stencil
  recommendation. If it gives none, ask the assembler named in `assembly`.
  If neither gives one, choose a coverage, record it as a `hypothesis`, and
  report it; the footprint is not accepted on it.
- Keep every paste window clear of thermal-via locations, by at least the
  clearance the manufacturer or assembler gives.
- An exposed pad split into several copper pads with the same number counts
  under the pin-map contract as a duplicated pad. `edit_footprint_pad` with
  `match_all: true` edits all of them.
- Unnumbered paste and mask pads are not electrical pads. They are not
  counted in the pin-map record's pad counts; list them in the land-pattern
  source record instead.

### Paste reduction on other pads

Most leads take paste matching the pad. Reduce it only where the
manufacturer or assembler calls for it, typically fine-pitch leads and large
pads. Draw the reduction as aperture geometry: the copper pad leaves out
`F.Paste`, and an unnumbered `F.Paste` pad of the reduced size sits on it.

Check each reduced aperture against the stencil thickness T from `assembly`:
area ratio = (L·W) / (2·(L + W)·T), at least 0.66 for paste to release
(IPC-7525). Below that, report it to the assembler rather than shrink further.

### Mask-defined and copper-defined pads

- Pads are copper-defined by default: the mask opening is larger than the
  copper by the board's mask expansion. This is the usual choice for leaded
  and QFN perimeter pads.
- Use mask-defined pads only where the manufacturer specifies them: the
  copper pad leaves out `F.Mask` and is drawn larger, and an unnumbered
  `F.Mask` pad of the specified opening sits on it.

### Mask strip between fine-pitch pads

The strip of mask between neighbouring openings is the pitch minus the pad
width minus twice the mask expansion. Check it against the minimum mask web
in the `fab` capability. Where it is below that minimum, the fab removes it
anyway, so draw it deliberately: one unnumbered `F.Mask` pad over the whole
row, and `set_footprint_metadata` with `allow_soldermask_bridges` added to the
footprint's attributes so DRC accepts the merged opening. Record it.

## Vias in thermal pads

An open via inside a pasted area draws solder down the barrel: it voids the
joint and can leave solder on the far side. Choose the via treatment in this
order and record it:

1. The manufacturer's note for the package (via count, drill, pitch, and
   whether the vias are tented, plugged or filled).
2. Open vias with every paste window kept clear of them. This needs no extra
   fab process and suits most QFN thermal pads in this board class.
3. Tented vias (mask over the via, usually on the far side): cheap, but can
   trap flux or air. Plugged vias (resin or mask in the barrel): stop most
   wicking.
4. Filled and capped vias (IPC-4761 Type VII): a flat, solderable pad that
   paste may cover. Use it only when the manufacturer requires it or the pad
   is too small to keep paste clear of the vias.

Confirm the chosen treatment is in the `fab` capability, and state it on the
fabrication order; the footprint alone does not tell the fab. Confirm how the
via pads render on the mask layers before accepting the footprint. If the
treatment the part needs is not in the `fab` capability, report it; do not
substitute another treatment silently.

Skipped here: bottom-side placement (KiCad mirrors paste and mask itself),
and BGA or microvia via-in-pad, which is outside this board class.
