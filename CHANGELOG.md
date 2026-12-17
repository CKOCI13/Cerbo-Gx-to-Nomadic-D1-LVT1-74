# Changelog

What changed in each version of the driver (`VERSION` in `dbus-nomadic-dcdc/dbus-nomadic-dcdc.py`).

## 2.0.0 (2026-12-08): upgraded-wiring version (this repository)

First version of the copy for an LVT1 with **2/0 cable, a 200 A breaker and two 250 A alternators**, made from
cerbo-nomadic-d1 v1.7.0. Not for stock vans.

- **12 V cable limit** `lv_current_max` (180 A here, at most 200 A; 120 A built in). The driver refuses to start
  if a buck limit above `lv_current_max - 2` (and never above the D1's 178 A), or a boost limit above
  `lv_current_max × 0.92 × 12.3 / 58 - 2`, is configured; and in Automatic it switches the D1 Off (boost paused)
  if the D1 measures more than `lv_current_max` on the 12 V side for 2 s.
- **Higher limits:** buck max 178 A (default 160 A), boost max 33 A on the 48 V side (default 33 A), for two
  200 A Mechanical Products Series 17 breakers (180 A = 90 %).
- **`automatic = surplus`** (new default): boost only the spare 12 V power. Starts once the 12 V side holds
  14.0 V, then adjusts the boost current limit about once a second to hold the 12 V side at 13.6 V (13.2 V when
  driving, recognised from the power boosted). Stops after 2 min with no spare power or below 12.8 V. Fixes the
  boost on/off loop that drained the chassis AGMs when parked with a little sun (seen 2026-12-08).
- **Thresholds in config.ini** (`[automatic]`): buck_below, buck_exit_above, buck_target, boost_from,
  boost_stop_below, confirm, boost_retry and the surplus settings, checked at start so buck and boost can't fight.
- Web page: shows the boost current the Cerbo is sending in surplus mode and the cable limit.
- Pretend D1 (`--simulate` and tests): optional 12 V solar charger.
- New tests: `tests/test_surplus.py` (surplus boost parked and driving, the cable limit, thresholds).
- Built-in values (no config.ini) stay the stock van's safe ones: buck max 118 A, boost max 21 A, cable 120 A.
- Docs: the installation guide and safe test plan (HTML and PDF) describe this version: the upgraded-wiring
  warning, `automatic = surplus`, `lv_current_max = 180`, 178 A / 33 A limits, a new stage 7 (surplus boost, then
  the limits raised in steps while watching the breaker temperature), and this repository's release link.

## 1.7.0 (2026-11-09)

- **Command timing.** The D1 expects the Cerbo's control command every 10 ms, and nobody had measured whether a busy Cerbo actually keeps that up. The driver now does:
  - **Cerbo device card:** "Command gap (worst, 1 min)" in ms (should be about 10) and "Late commands (1 min)", the commands that came more than 20 ms after the one before (should be 0).
  - **Web page (Details):** commands per second (should be 100), worst gap in the last minute, late commands in the last minute and since start, gaps over 100 ms and the worst gap since start.
  - **D-Bus / MQTT / Node-RED:** `/Nomadic/Tx/Sent`, `Errors`, `Rate`, `WorstGap`, `LateLastMinute`, `Late`, `LongGaps`, `WorstGapEver`.
  - **Log:** a warning when a gap is over 100 ms, at most once a minute.
- A pause in sending (hands-off automatic, port not found yet, send errors) isn't counted as a gap.
- Display only: what is sent to the D1, and when, is unchanged. The figures give a baseline for a Cerbo GX MK2, to compare with the faster Cerbo GX MK3.
- New tests: `tests/test_tx_timing.py`.

## 1.6.1 (2026-11-05)

- **Precharge status reads "Not used"** instead of "Reserved" (the CAN document's name for the 0 the D1 sends, as it doesn't use precharge), on the switch pane, VRM and the web page.

## 1.6.0 (2026-11-05)

- **The D1's temperature on more screens, with warnings.** The D1 now also appears as a **temperature sensor** named "DC-DC D1": a gauge on **Levels › Environment**, an entry in the device list, a choice for the Brief page's centre circle, and an input for a Cerbo relay's temperature control. Its type is **Water heater**, the only gauge scale (32–212 °F) that covers a working converter (a D1 read 180 °F while boosting in the first real test; the Generic gauge stops at 140 °F).
- **No more "Battery temperature".** The D1's own temperature was published as `/Dc/0/Temperature`, which a DC-DC converter's device page labels "Battery temperature". It's left out of that page now; the sensor, the switch pane and the web page show it.
- **Warning and alarm.** The converter says nothing until it starts derating, so the driver warns first. Levels from the D1 manual (Rev D, IV.B): full output up to 221 °F (105 °C), derating 221–248 °F, fault above 248 °F (120 °C). Defaults: **warning at 212 °F (100 °C)**, **alarm at 221 °F (105 °C)**, in a new `[temperature]` part of `config.ini`. The switch pane's Alarm item names it ("Temperature high" / "Temperature very high", red at the alarm), `/Alarms/HighTemperature` carries it, and the web page shows the level and a message. Each clears 5 °F (3 °C) below where it came on. Display only: nothing sent to the D1 changes.
- **Safe Test Plan:** the "stop at once" rule now points at the 212 °F warning instead of 176 °F, since a D1 boosting hard normally reads about 180 °F.
- Also in this release, from updates that hadn't been merged yet:
  - **Safe built-in current limits.** If `config.ini` is missing or a limit line is deleted, the driver falls back to the same limits as the shipped file (buck 120 A, boost 23 A on the 48 V side, for a stock LVT1's 2 AWG cable on a 150 A fuse) instead of the D1's factory 178 A / 57 A.
  - **Web page is view-only without a password.** With `password` empty (the default) the page still shows everything, but its buttons are greyed out and `POST /api/control` is refused (`403`) until a password is set. The Cerbo screen and VRM are unchanged.
  - **Stricter automatic port detection.** `interface = auto` only accepts a CAN port once it has heard 8-byte frames of both the converter's status (0x066) and readings (0x088), so a stray frame on another bus can't make the driver start sending there.
  - **Fahrenheit.** The web page shows temperatures in the unit set on the Cerbo (**Settings → General → Display & Appearance → Data units → Temperature**); `temperature_unit = fahrenheit` or `celsius` in `[web]` forces one. Docs give °F first.
- New tests: `tests/test_temperature_levels.py`, `tests/test_temperature_unit.py`.

## 1.5.1 (2026-11-04)

- **Fix: the driver crashed on the Cerbo GX as soon as it opened the CAN port.** The Cerbo runs 32-bit Python, where Python's `socket.CAN_EFF_FLAG` is a negative number, and building the CAN receive filter from it failed with `struct.error: 'I' format requires 0 <= number <= 4294967295`. The service then restarted every few seconds, so the converter never stayed on the Cerbo's screen or in the device list. The driver now uses the fixed values from Linux's `can.h`. The tests ran on 64-bit PCs, where the constant is positive, so they missed it; a new test (`tests/test_can_filter_32bit.py`) builds the filter with the 32-bit value. Found in the first test on real hardware.

## Documentation update 2 (2026-10-25, driver unchanged)

- **Plain-language pass** for the README, Installation Guide and Safe Test Plan: long sentences split up, the troubleshooting checklist made into a numbered list, and new glossary entries (lever connector, current limit, Automatic with limits).
- **New test, `tests/test_spec_conformance.py`:** checks the driver independently against Nomadic's CAN interface document, the Rev D manual and Victron's USB install script.

## Documentation update (2026-10-25, driver unchanged)

- **Cable: no CAN ground wire.** The Cerbo and the D1 already share the van's negative, and the Cerbo's VE.Can 2 port isn't isolated, so the white/green wire (RJ45 pin 3) is now left unused and insulated. The guide adds a one-time check of the voltage between the Cerbo's negative and the D1's GND.
- **Joining with lever connectors.** The D1's signal plug already has labelled CAN_H and CAN_L wires, so the guide now joins them to the network cable's brown pair with two 3-way lever wire connectors (e.g. WAGO 221-413), with the 120 Ω resistor between the connectors. No crimping.
- **New wiring pictures** from one shared source (`docs/src/wiring.html`, rebuilt with `node docs/src/build-wiring.cjs`), including a close-up of the two lever connectors and the resistor. Installation Guide, Safe Test Plan, driver reference, README and "How it works" updated.

## 1.5.0 (2026-10-25)

- **Automatic with limits** (new default, `automatic = limited`): in Automatic the Cerbo now chooses buck, boost or standby itself, by the D1 manual's own rules (buck below 12.5 V while the 48 V side is 41–58 V, standby to 13.5 V, boost from 13.5 V until 12.3 V), and sends the configured current limits every 10 ms, so owners never pick Buck or Boost and the 12 V cable stays within its limit. Each change waits 2 s (an engine-crank dip is ignored), boost waits 60 s after a low-voltage stop (no buck/boost flapping on a weak alternator), it never asks for buck and boost together or goes straight from one to the other, and it sends Off if the readings stop. The web page and `/Nomadic/Control/AutoReason` say what it chose and why. `automatic = hands_off` keeps the old behaviour (send nothing). New tests (`tests/test_auto_logic.py`) include a 20-minute closed loop against the pretend D1: at most 100 A on the 12 V side, against 263 A with the D1's own logic.
- **Pretend D1:** now has an engine that starts and stops every 3 minutes, and boosts at its factory limits in hands-off mode.
- **Safe Test Plan:** stages 3–5 now set `automatic = hands_off`; a new stage 6 tests Automatic with limits. The D1's test plan now has an HTML source and is rebuilt by `docs/src/build.cjs`.
- **CAN port profile you can actually choose:** the guide said to set the converter's port to *Up, but no services*. Victron's current screen software (gui-v2, Venus OS v3.80+) hides that option and won't let you pick it. The guide, the driver reference and the `--scan` advice now say **VE.Can (250 kbit/s)** or **CAN-bus BMS LV (500 kbit/s)**; the driver reference shows how to set *Up, but no services* over SSH if you want it.
- **Start-up script fix (USB stick and normal installs):** Venus OS only runs `/data/rc.local` when it is executable, and when another add-on ends that file with `exit 0`, a line added after it never runs. `install.sh` now puts its line before the first top-level `exit`, moves it there if an older version left it after one, and always makes the file executable. New tests cover it, and the USB file was checked against Victron's own `update-data.sh`.
- **USB file names:** the README and guide now warn that a browser-renamed file such as `... (1).tar.gz` is skipped by the Cerbo (names with spaces don't work) and must be renamed back.
- **Boost current limit explained:** `boost_current_limit` is counted on the 48 V side, so the 12 V cable and breaker carry up to about 5 times as many amps (30 A boost is about 154 A on the 12 V side at worst). The README, `config.ini` and the guide now give the conversion and a worked example for a 150 A breaker.
- **D1 manual Rev D:** references updated from Rev C. The guide now gives Rev D's fuses: 3 A for KL30 and 1 A for KL15.
- **Current limits preset for a stock Grand Design LVT1** (2 AWG cable on a 150 A fuse, kept to 120 A): `buck_current_limit_max = 120`, `boost_current_limit_max = 23` (about 118 A on the 12 V side at worst), and Boost now starts at 20 A. Raise them only if your cable and fuse are bigger.
- **KL15 joined to KL30** (as on the LVT1): the safety notes and troubleshooting now say to pull that wire's fuse, since there is no KL15 switch.

## 1.4.0 (2026-10-17): test release

- **Finds its CAN port by itself:** `interface = auto` is the new default. The driver listens on every CAN
  port and uses the one it hears the D1 on, so the same file works on any Cerbo (`can1` on the original,
  `vecan1` on the MK2) with no settings to edit. Nothing is sent before the converter has been heard, and only on its port. The device page shows the port it found.
- **USB stick / SD card installs once:** the file is now `venus-data-nomadic-d1.tar.gz`, and after installing, the
  Cerbo renames it on the stick to `...tar.gz.installed`, so leaving the stick in can't reinstall it or put old
  settings back. A ready-made file is attached to each release, so you no longer need to build it.
- **Venus OS "Modification checks":** the guide now says to check that modifications are enabled (the default);
  when they are off, Venus OS disables the start-up script and the driver disappears after a restart.
- **Cerbo CAN port instructions:** the guide and README now cover both Cerbo models. On a **Cerbo GX MK2**, use
  **VE.Can 2** with "Up, but no services". On an **original Cerbo GX**, the BMS-Can port only runs at 500 kbit/s and
  can't be set to "Up, but no services", which the old step 3c asked for.
- **Install from a USB stick or SD card, with no network or SSH:** `Cerbo Setup.bat` option U (or
  `make-usb-installer.sh`) makes the installer file; Venus OS unpacks it at boot and its hook installs the service.
- This repository is now the **control edition, for advanced users.** A separate **monitor-only edition**, which
  never sends the D1 anything, is at [cerbo-nomadic-d1-monitor](https://github.com/CKOCI13/cerbo-nomadic-d1-monitor).
- New README section: **limiting current to protect fuses and wiring**, and why that limit is not a replacement for
  correctly sized fuses and cables.

## 1.3.0 (2026-10-06): safe testing

- **Simulation mode** (`--simulate`, Cerbo Setup option 9). The real driver runs against a pretend D1 and never
  opens a CAN socket. It registers separately, so it can run next to a real installation.
- **Test timer** (`test_timer` in `config.ini`): Buck or Boost switches itself to Off after a set number of minutes.
- **"Find the converter"** now shows each port's bitrate and CAN state, and spots a D1 talking at the other
  speed from the bus error count.
- **Buck target default 13.5 V,** the usual target for charging chassis batteries.
- **Safe Test Plan** document.

## 1.2.0 (2026-10-05): matched to the D1 manual

- **Automatic mode is the default.** The driver sends nothing and the D1 runs on its own logic, exactly as without
  a Cerbo. Off, Buck and Boost take control only when chosen.
- **Separate buck and boost current limits,** because the D1's limits differ by direction (178 A / 57 A).
- **Limits match the D1 manual:** buck target 10–13.5 V, boost target 42–57.8 V.
- **Cable instructions match the D1's 6-pin signal connector:** CAN-H on pin 1, CAN-L on pin 2, KL15 / KL30
  power-up wires, CAN ground to the common ground, and a 120 Ω terminator at the D1.
- **`--scan`** finds which Cerbo port the converter is on.
- **`Cerbo Setup.bat`,** a menu-driven Windows helper that copies, tests and installs the driver.
- Precharge controls are hidden by default. Short status labels fit the GX tiles.

## 1.1.0 (2026-10-05): Victron screen and VRM

- **Readings and controls in the GX switch pane, device page, VRM portal and VRM app,** via Victron's switch API.
- Names, cards and visibility changed on the GX are remembered.
- Alarms are sorted most serious first.

## 1.0.0 (2026-10-05): first version

- Decodes the D1's CAN messages and publishes them on D-Bus as a DC-DC converter.
- Sends the control message every 10 ms, with limits on every value and a pause before reversing direction.
- Built-in web page with a JSON API and an optional password.
- `--monitor` listen-only tool. Installs as a Venus OS service that survives firmware updates.
