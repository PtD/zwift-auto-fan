# Board Decisions: Layer Count and Ground Strategy

Make these decisions before placement and before `add_layer`, and record them
in the project's `design-intake.md` (the `konnect` skill's design intake
record). They read the intake `scope`, `rails`, `stackup`, `fab`,
`environment` and `compliance` fields, plus the schematic and the datasheets.
If a field the decision needs is missing or a `hypothesis`, the board decision
is `INCOMPLETE` and names that field. Do not guess a layer count.

## Board class

This guidance covers 2–4 layer digital, MCU and modest mixed-signal boards,
with USB 2.0, switching regulators and pre-certified RF modules. It does not
cover high voltage beyond SELV (so no creepage or isolation design), discrete
RF design, precision analog, interfaces faster than USB 2.0 High Speed, or more
than 4 layers. If the design needs any of these, stop and report `INCOMPLETE`,
naming the item. Do not apply these rules to it.

## Layer-count rule

Use 4 copper layers if any of these triggers holds:

- any switching regulator or other switched power stage;
- USB 2.0 High Speed data;
- a pre-certified RF module;
- a part or interface whose datasheet layout guide requires an unbroken ground
  plane or controlled impedance.

Otherwise 2 layers are acceptable.

- Choosing 4 layers when no trigger holds is not a departure.
- Choosing 2 layers despite a trigger is a **departure**. Record the trigger,
  the reason, the mitigation, and who accepted it. It is not a refusal.

`add_layer` adds inner copper in pairs, so the count is 2 or 4.

## Ground strategy, 4 layers

| Layer | Role |
|---|---|
| `F.Cu` | Parts and signals. Fast signals and switch nodes route here. |
| `In1.Cu` | GND, continuous, no tracks. The reference plane for `F.Cu`. |
| `In2.Cu` | Power pours + GND fill elsewhere; slow signals only. |
| `B.Cu` | Parts and slow signals. A fast net on `B.Cu` only where `In2.Cu` under it is GND. |

`In1.Cu` is the first copper added after the placement checkpoint: one GND
zone over the whole board with `add_zone`, then `refill_zones`. Any track on
`In1.Cu` breaks the plane; there is none.

For the autorouter, `In1.Cu` is also typed `power` in KiCad's Board Setup
(the user sets it; no Konnect tool does). The export then writes it as a
plane and keeps every other net off it. SMD pads on GND reach it only through
a locked via placed beside each pad before export. The `In2.Cu` pours are
added after routing. See the SKILL.md Routing section.

## Ground strategy, 2 layers

- `B.Cu` carries a GND pour, kept as unbroken as routing allows.
- `B.Cu` tracks that cut the pour are short and never run under fast or
  switching nets.
- The pour is added after routing when the rest of the board is autorouted,
  because a zone blocks Specctra export (see the SKILL.md Routing section).

## One ground

Use one ground net on every board in this class. Do not split AGND and DGND:
separate analog from digital by placement, so return currents stay under their
own circuits. A datasheet that requires a split or star ground marks the
design as precision analog, which is out of class: stop as above.

## Record

Set the intake `stackup` field's layer count and ground strategy to
`decided`, and fill the **board decisions** record in `design-intake.md`:

- layer count and the triggers found (or "none");
- the role of each copper layer, from the tables above;
- the stackup source (intake `stackup` and `fab`);
- departures, each with trigger, reason, mitigation and who accepted it.

On a board that is already partly routed, make the decision anyway, record
any existing copper that departs from it, and do not rip up routing unless the
user asks.
