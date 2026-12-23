# Electrical Design from the Datasheet

Read this before choosing a support circuit or any component value, and before
calling a schematic correct. It turns "the datasheet decides" into steps an
agent can follow and a reviewer can check.

ERC proves wiring consistency, not circuit correctness. Nothing here replaces
ERC; it covers what ERC cannot see: values, ratings and topology.

## Scope

The board class is the one in the `konnect` skill's design intake record
(`references/design-intake.md`, "Board class"). If a block is outside it
(above SELV, discrete RF, precision analog, an interface faster than USB 2.0
High Speed), stop and tell the user. Do not apply this procedure to that block.

Named and skipped: Monte Carlo or worst-case tolerance analysis, temperature
drift beyond the datasheet's own curves, and EMC pre-compliance. They are
outside this board class's needs.

## Design from the datasheet

For each IC or functional block:

1. Find the datasheet or reference design for the exact MPN and package
   suffix. Record the document, revision and figure number of the
   manufacturer's typical application circuit. For a pre-certified RF module,
   use the module's integration guide.
2. Use that circuit's topology and values as the baseline.
3. Record every departure from the baseline: what changed, why, and the
   evidence. A departure with no recorded reason is a defect.
4. Calculate every value the datasheet leaves to the designer (see
   [Calculations](#calculations)). Never pick one from a table of typical
   values.
5. Run every [required check](#required-checks) that applies to the block,
   and record its result.
6. Only then run the connectivity and ERC verification workflow in the
   `kicad-schematic` skill.

If the datasheet is missing, ambiguous, or for a different suffix, the block is
`BLOCKED`: report it and what is needed. Do not fall back to a "typical" value.

Cases that occur in normal designs:

- **No application circuit** (passives, connectors, many discretes): the
  baseline is the part's electrical characteristics table. Record "no
  reference circuit" once for the block.
- **Datasheet and eval board disagree:** choose one, cite it as the baseline,
  and record the other as a departure.
- **Pre-certified RF module:** a departure from the integration guide can void
  the certification. Record it against the intake `compliance` field and tell
  the user.

## Required checks

Each check names its inputs, how to decide, and what to record. A check that
does not apply to a block is recorded as `n/a` with the reason. Intake fields
(`rails`, `environment`, `compliance`) come from the project's
`design-intake.md`; a missing or `hypothesis` field makes the check
`INCOMPLETE` by name.

### Absolute maximum ratings and derating

- **Inputs:** `rails` (voltage and tolerance), `environment` (transients, ESD
  exposure, temperature), `compliance`; each part's absolute maximum and
  recommended operating tables.
- **Decide:** the worst-case voltage on each pin is the rail's maximum plus
  tolerance plus the transients `environment` names. It must stay within the
  *recommended operating* conditions, not merely below the absolute maximum.
  For a ceramic capacitor, read the exact MPN's DC-bias curve at the working
  voltage; the effective capacitance must still meet the datasheet's minimum.
  The derating margin comes from `compliance` or the part manufacturer. If
  neither gives one, record the chosen margin as a `hypothesis`.
- **Record:** pin or part, worst-case stress, limit, margin.

### Strapping and boot-mode pins

- **Inputs:** the datasheet's list of pins sampled at reset or power-up, and
  the boot mode each target configuration needs (normal run, programming).
- **Decide:** each strap reaches its required level during the datasheet's
  sampling window. Anything else on that net (an LED, a peripheral input, a
  bus pull resistor, a connector) must not override it in that window.
- **Record:** pin, required level per boot mode, what sets it, what else is on
  the net.

### Power sequencing and inrush

- **Inputs:** `rails` (each source and its limit); the datasheets' ordering,
  ramp-rate and power-good requirements.
- **Decide:** the enable and power-good chain implements every required order
  and ramp between rails. Inrush current is the total downstream capacitance
  times dV/dt; compare it with the source limit in `rails`. A USB-powered
  device is also bound by the USB 2.0 specification, §7.2.4.1: at most 10 µF
  in parallel with 44 Ω seen on VBUS at attach. Capacitance beyond that needs
  a soft-start or load switch, recorded as part of the block.
- **Record:** rail order, the mechanism that enforces it, inrush estimate
  against the limit.

### Reset and enable

- **Inputs:** the IC's reset and enable thresholds (minimum and maximum),
  minimum reset pulse width, and the supply ramp from the sequencing check.
- **Decide:** reset is held until the supply is inside its operating range,
  for at least the minimum pulse width. No reset or enable pin floats. An
  enable divider is checked against the threshold *range*, not the typical
  value, after resistor tolerance (see
  [Feedback and other dividers](#feedback-and-other-dividers)).
- **Record:** pin, threshold range, how it is driven, worst-case result.

### Logic-level compatibility

- **Inputs:** each driver's VOH(min) and VOL(max) at its load, each receiver's
  VIH(min), VIL(max) and absolute maximum input voltage, and the rail of each
  side.
- **Decide:** VOH(min) ≥ VIH(min) and VOL(max) ≤ VIL(max), and the receiver's
  absolute maximum holds at the driver's rail (5 V tolerance, including while
  the receiver is unpowered). If any fails, choose a level shifter by direction
  and speed: open-drain bidirectional for I²C-style buses, direction-controlled
  push-pull for fast or one-way signals.
- **Record:** net, driver and receiver levels, result, any level shifter and
  why.

### Protection at the interface

- **Inputs:** `environment` (ESD exposure), `compliance`, `rails`; the
  protected pin's absolute maximum; the signal's speed.
- **Decide:** ESD or TVS protection sits on the connector-side net, ahead of
  any branch, so a strike reaches the protector first. Its standoff voltage is
  at least the line's maximum working voltage; its clamp voltage at the
  expected surge current is at most the protected pin's absolute maximum; its
  capacitance fits the signal (USB 2.0 High Speed data lines need a low-
  capacitance part). For reverse polarity, choose a series diode or a P-FET
  from the dropout the downstream rail can lose. This check fixes the
  schematic topology only; board placement belongs to layout.
- **Record:** interface, protector, standoff, clamp, capacitance, result.

## Calculations

Each calculation gives a formula, where every input comes from, and one row in
the calculations record. When an input is not known before layout (stray or
bus capacitance), use an estimate recorded as a `hypothesis` and recheck it
after layout. A `hypothesis` input never supports a PASS.

After rounding a result to an E-series value, recheck the constraint with the
part's tolerance. If no value meets every constraint, report that; do not
pick a value anyway.

### Crystal load capacitors

- CL = C1·C2/(C1 + C2) + Cstray. With C1 = C2 = C: C = 2·(CL − Cstray).
- CL: the crystal datasheet for the exact MPN.
- Cstray: the oscillator pins' capacitance from the MCU datasheet plus a board
  trace estimate (a `hypothesis` until layout).
- Also check the crystal's ESR and shunt capacitance against the MCU
  oscillator's limits (maximum ESR, or the gain-margin rule its datasheet or
  application note gives). Fit a feedback or series resistor only if the MCU
  datasheet calls for one.

### Pull-up resistors

For I²C:

- Rmin = (VDD − VOL(max)) / IOL. Rmax = tr / (0.8473 · Cb). Both are from NXP
  UM10204 (I²C-bus specification, Rev. 7.0), §7.1.
- Per mode, UM10204 §6.1 (Tables 9 and 10) gives: Standard-mode tr ≤ 1000 ns,
  IOL = 3 mA at VOL = 0.4 V; Fast-mode tr ≤ 300 ns, IOL = 3 mA; Fast-mode Plus
  tr ≤ 120 ns, IOL = 20 mA. Bus capacitance Cb is at most 400 pF (550 pF in
  Fast-mode Plus). Use the lower IOL of the specification and every device on
  the bus.
- Cb: the sum of every device's pin capacitance from its datasheet plus a
  trace and connector estimate (a `hypothesis` until layout).
- If Rmin > Rmax, no valid value exists. Report it and lower Cb, lower the
  speed, or add a bus buffer.

For a general-purpose pull-up (enable, chip select, open-drain flag):

- Rmax: the input's leakage current times R must leave the line above the
  receiver's VIH(min). Rmin: the current through R when the driver pulls the
  line low must stay within the driver's sink rating at its VOL(max). Both
  inputs come from the two parts' datasheets.

### LED resistors

- R = (Vhigh − Vf@If − Vlow) / If.
- If: chosen for the brightness needed, within the LED's rating and the
  driver's source or sink limit.
- Vf@If: read at that If from the LED's own datasheet curve, not a colour
  rule of thumb.
- Vhigh: the supply, or the driver's VOH at If when a pin sources the current.
  Vlow: 0 V to ground, or the driver's VOL at If when a pin sinks it.
- Check the resistor's power, P = If²·R, against its rating.

### Decoupling and bulk

- Count, value, dielectric and placement per supply pin come from the IC
  datasheet or its application circuit.
- Effective capacitance is taken after DC-bias loss at the working voltage
  (see [Absolute maximum ratings and derating](#absolute-maximum-ratings-and-derating)).
- A regulator's input and output capacitors must meet its stated capacitance
  and ESR or stability range.
- If the datasheet gives nothing, a value may be used only as a `hypothesis`,
  recorded as such, with what would confirm it.

### Feedback and other dividers

- Vout = Vref · (1 + Rtop / Rbottom), so Rtop = Rbottom · (Vout / Vref − 1).
- Vref and its tolerance, and the recommended divider current or resistor
  range, come from the regulator datasheet.
- After rounding to E-series values, compute the output range from Vref's
  tolerance and both resistors' tolerances, and check it against every load's
  supply range.
- An enable or under-voltage divider is the same calculation against the
  threshold range.

## Record format

Keep these three tables under their headings in the project's
`design-intake.md` (the template in the `konnect` skill's
`references/design-intake.md` has them). One row per block in circuit
departures, even when there is no departure, so the baseline is cited.

**circuit departures**

| Block | Baseline (document, revision, figure) | Departure | Reason and evidence |
|---|---|---|---|

**calculations**

| Ref | Quantity | Formula | Inputs and sources | Result | Chosen value | Margin |
|---|---|---|---|---|---|---|

**electrical checks**

| Block | Check | Inputs and sources | Result |
|---|---|---|---|

A required check with no result, or a departure with no reason, makes the
schematic `INCOMPLETE`.

## Reviewing a design with no record

When an existing design has no `design-intake.md` or no row for a value, report
each untraceable value as "unverified value". That is not a defect on its own,
and not a fabrication blocker unless the value is shown to be wrong.
