# Design Intake Record

One written requirements record per project, kept as `design-intake.md` beside
the project's `.kicad_pro` so it is visible and version-controlled. It is the
"exact requirements" item at the top of every evidence order in these skills;
that order does not change.

## When to read or create it

- Read it before a new build, a footprint, a layout, or a readiness task.
- If it does not exist, create it with the user from the template below. Ask
  for each field; do not fill one in from a default.
- A narrow edit (for example "change R5 to 4.7k") does not need it.
- A review reads it and reports missing fields. It does not create or edit it.
  The design owner creates it when a gate first needs it.

## Field states

Every field has exactly one state:

| State | Meaning | Required with it |
|---|---|---|
| `given` | The user or a governing document stated it | Its source |
| `decided` | Chosen during design | Reason and source |
| `hypothesis` | Provisional; may guide work | What would confirm it |
| `n/a` | Does not apply to this design | The user's stated reason |

A field that is absent is **missing**. `n/a` is not missing: "no EMC target",
with the user's reason, is an answer.

## How gates use it

Each gate names the fields it reads. If one of those fields is missing or a
`hypothesis`, the gate's result is `INCOMPLETE` and names that field. A
`hypothesis` may be used provisionally but never supports a PASS. A gate blocks
only on the fields it reads, not on the whole record.

If the record conflicts with a datasheet (for example a rail above a part's
absolute maximum), the datasheet wins. Report the conflict to the user; do not
silently edit either side.

## Board class

These skills cover 2–4 layer digital, MCU and modest mixed-signal boards, with
USB 2.0, switching regulators, and pre-certified RF modules. They do not cover
high voltage beyond SELV, discrete RF design, precision analog, interfaces
faster than USB 2.0 High Speed, or more than 4 layers. If `scope`, `rails`,
`stackup` or `compliance` puts the design outside this class, say so before
starting; the guidance gives no basis for those decisions.

## Template

Copy this into `design-intake.md` beside the `.kicad_pro`. Replace each
`<...>`, and give every field a state.

```markdown
# Design intake: <project>

## scope
State: <given|decided|hypothesis|n/a> — Source: <...>
- Functional blocks: <...>
- Interfaces (connectors, buses, radios): <...>

## rails
One entry per rail.
- <name>: <voltage> V; continuous <A>; peak <A>; source <regulator, connector, battery>;
  source limit <A, and any current limit or fuse>
  State: <...> — Source: <...>

## fab
State: <...> — Source: <...>
- Fabricator and service tier: <...>
- Capability source and retrieval date: <URL or document, date>

## stackup
State: <...> — Source: <...>
- Layer count and stackup, or the inputs to choose them: <...>
- Copper weight (outer / inner): <...>
- Ground and reference-plane strategy: <...>

## mechanical
State: <...> — Source: <...>
- Board outline, enclosure, mounting, connector and height limits: <...>

## environment
State: <...> — Source: <...>
- Ambient temperature range, airflow, humidity, vibration, ESD exposure: <...>

## compliance
State: <...> — Source: <...>
- EMC, safety, RF certification targets: <...>

## assembly
State: <...> — Source: <...>
- Assembly method and sides; who assembles: <...>

## test
State: <...> — Source: <...>
- Test, programming and bring-up needs: <...>

## departures
Design changes the user approved because a tool refused or could not
represent the design: what changed, why, and when the user approved it.

## circuit departures
One row per block, even with no departure, so the baseline is cited. These
three tables, **sheet plans** and the three board records below are records,
not fields; they have no State line. Rules: the `kicad-schematic` skill's `references/electrical-design.md`.
| Block | Baseline (document, revision, figure) | Departure | Reason and evidence |
|---|---|---|---|

## calculations
| Ref | Quantity | Formula | Inputs and sources | Result | Chosen value | Margin |
|---|---|---|---|---|---|---|

## electrical checks
| Block | Check | Inputs and sources | Result |
|---|---|---|---|

## sheet plans
One table per sheet file. Rules: the `kicad-schematic` skill's
`references/sheet-layout.md`.
| Sheet | Page size | Block | Members | Nets in | Nets out | Power | Flow position |
|---|---|---|---|---|---|---|---|

## board decisions
Rules: the `kicad-pcb` skill's `references/board-decisions.md`.
- Layer count and triggers found: <...>
- Role of each copper layer: <...>
- Stackup source: <...>
| Departure | Trigger | Reason | Mitigation | Accepted by |
|---|---|---|---|---|

## placement checkpoint
Rules: the `kicad-pcb` skill's placement checkpoint.
| Board revision | Render, score, courtyard, connector and keepout evidence | Accepted by and when |
|---|---|---|

## layout physics
Rules: the `kicad-pcb` skill's `references/layout-physics.md`.
| Check | Verdict | Evidence or reason |
|---|---|---|
```

## Field keys used by the gates

| Gate | Fields |
|---|---|
| `kicad-pcb` netclasses and predefined sizes | `fab`, `stackup` |
| `kicad-pcb` copper pour | `stackup` (ground strategy) |
| `kicad-pcb` `references/design-rules.md` | `fab`, `stackup`, `rails`, `environment`, `compliance`, `mechanical`, `assembly` |
| `kicad-pcb` `references/trace-width-table.md` | `rails`, `stackup`, `environment` |
| `kicad-pcb` `references/board-decisions.md` | `scope`, `rails`, `stackup`, `fab`, `environment`, `compliance` |
| `kicad-pcb` placement checkpoint | `mechanical` |
| `kicad-pcb` `references/layout-physics.md` | `rails`, `stackup`, `fab`, `assembly`, `test`, `compliance` |
| `kicad-manufacture` order contract | `fab`, `assembly` |
| `kicad-schematic` `references/electrical-design.md` | `rails`, `environment`, `compliance` |
| `kicad-schematic` `references/sheet-layout.md` | `scope` |
| `kicad-library` `references/land-patterns.md` | `fab`, `assembly` |
| `kicad-review` design checklist | `rails`, `stackup`, `environment`, `mechanical` |
| `kicad-review` power-rail audit follow-up | `rails` |
| Schematic build agent, step 1 | Creates or reads the record |
| Design review agent, Phase 3 | Reads the record; does not create it |

One record per project. Gates read it when they check; nothing detects a stale
record for them.
