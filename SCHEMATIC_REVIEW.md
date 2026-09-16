# KB-01 Schematic Review

Status: **review only**. No schematic, PCB or library file was changed.

Reviewed on 2026-09-16 against:

- The KiCad netlist export of `KB-01_kicad/KB-01/KB-01.kicad_sch` (KiCad 10.0.6), all 9 sheets, 162 parts, 262 nets.
- Component positions from `KB-01.kicad_pcb` (for placement-coupled findings).
- The official CM5 IO board netlist in `CM5_IO/` (to confirm what was copied faithfully).
- Datasheets: BQ25895 (repo copy), CM5 datasheet, TS3USB30E, TPS61022, TLV700, Teseo-LIV4F, BMI270, CMT-0502-03 buzzer, Waveshare 3.5" DSI LCD (E) wiki.

How to read the tags:

```
BUG      Will not work as drawn. Fix before ordering boards.
RISK     Works on paper but marginal, unsafe, or depends on luck.
IMPROVE  Better design available at low cost.
HYGIENE  Documentation, BOM, ERC or naming. No electrical effect.
```

Where a number comes from my own estimate rather than a datasheet, it says **estimate**.

---

## 1. Top findings, ranked

### 1.1 BUG. USB D+ and D- are crossed at the mux U2

**What the netlist shows.**

```
J3 (USB-C)  A6/B6 = D+  ---- net USB_D+  ---- U2 pin 5  (TS3USB30E "D-")
J3 (USB-C)  A7/B7 = D-  ---- net USB_D-  ---- U2 pin 3  (TS3USB30E "D+")

U2 pin 1 D1+  ---- CHG_D+  ---- U1 BQ25895 pin 2 D+     (correct)
U2 pin 2 D2+  ---- MUX_D+  ---- CM5 pin 105 USB2_P      (correct)
```

The TS3USB30E datasheet pin table for the UQFN (RSW) package is: D+ = pin 3, D- = pin 5, D1+ = 1, D1- = 7, D2+ = 2, D2- = 6, GND = 4, OE = 8, VCC = 9, S = 10. The symbol matches that. The wiring on the common side does not.

**Effect.** The connector's D+ reaches the charger's D- and the CM5's USB2_N. USB enumeration fails or falls back to low-speed. BC1.2 detection in the BQ25895 misreads the source.

**Fix.** Swap the two labels on U2 pins 3 and 5 in `battery_charger.kicad_sch` (or swap them at J3). One edit, then re-run ERC.

**Confidence.** High. The official CM5 IO board wires J11 A6 (D+) straight to CM5 USB2_P, which confirms the CM5 side polarity.

### 1.2 RISK. Battery connector J4 is a JST PH, rated 2 A

J4 is `S2B-PH-SM4-TB` (JST PH, 2.0 mm pitch). JST rates PH at **2 A per contact**.

Currents through J4:

```
Charging      up to 2.7 A  (ILIM pin, R9 133 ohm -> 355/133 = 2.67 A typ)
Discharging   CM5 2.5 A at 5 V per datasheet power budget = 12.5 W
              + NVMe, GNSS, display  ->  ~15-18 W at the battery
              at 3.3 V battery, 92 % boost efficiency  ->  5-6 A   (estimate)
```

**Fix.** Use a connector rated for the discharge peak: JST VH (10 A), Molex Micro-Fit 3.0 (5 A per contact, use 2 contacts per pole), XT30 (15 A), or solder pads with 18 AWG wire. Check the cell pack's own wire gauge and its protection board (PCM) discharge limit at the same time.

### 1.3 RISK. USB mux U2 runs from 3.0 V, below its operating range

U2 (TS3USB30E) VCC is on `+3V_CHRG`, the 3.0 V output of U3 (TLV70430).

From the TS3USB30E datasheet: recommended VCC is **3 V to 4.3 V**, and the data I/O range is **0 V to VCC**. A 3.0 V LDO at ±2 % gives 2.94 V to 3.06 V, so the mux sits at or below its minimum. USB full-speed signalling swings to 3.3 V, and the BQ25895 drives **3.45 V** onto D+/D- during adapter detection. Both exceed VCC.

At low battery it gets worse: the LDO input is the diode-OR D4, so with 3.4 V on the cell the LDO sees about 3.1 V and drops out.

**Fix.** Change U3 to the 3.3 V part (TLV70433). Every other load on `+3V_CHRG` accepts 3.3 V: CM5 VBAT (2.5 V to 3.5 V per datasheet), the DSEL pull-up, the INT and ALRT pull-ups. It also brings the rail into the Teseo VBAT range (3.0 V to 3.63 V), which matters for finding 1.6.

### 1.4 BUG (mechanical). GNSS antenna plug does not fit the board connector

- The antenna called out on the GNSS sheet is **Taoglas FXP611.07.0092C**. Taoglas and the distributors list it with an **I-PEX MHF I (U.FL) plug** on a 92 mm cable.
- The populated RF connector is **J15, an SMA** (Molex 73251-2120). The U.FL socket J6 is DNP and excluded from the board.

**Fix.** Populate J6 (U.FL) and drop or DNP the SMA, or order the SMA variant of the antenna. The note "Use SMA instead for helical antenna" suggests SMA was meant for a different antenna. Pick one and make the BOM match.

### 1.5 RISK. SHT40 and BMP581 cannot read ambient where they sit

Positions from the PCB:

```
U13 SHT40    F.Cu  (69.9, 79.6)   directly opposite J1, the DSI connector (B.Cu, 70.05, 79.4)
U11 BMP581   F.Cu  (86.8, 79.5)
CM5 module   B.Cu  spans roughly x 49-105, y 97-134   ->  ~17 mm from U13
J8 NVMe      B.Cu  (92.3, 51.4)                        ->  ~36 mm from U13
```

- The CM5 dissipates several watts and the ground planes In1/In4 are solid copper. The SHT40 will report board temperature, not air temperature, and humidity derived from a wrong temperature is also wrong.
- Both sensors are on the front face, under the 3.5" display. There is no air path.

**Fix.** Move the SHT40 to a board edge with a milled slot on three sides (thermal moat), or put it on a small flex or daughter board in the enclosure vent. Give the BMP581 a vent hole or a membrane vent in the enclosure. Sensirion's SHT4x design guide covers the slot pattern.

### 1.6 IMPROVE. GNSS power control loses hot-start, and the enable pin floats

- U6 Teseo VBAT (pin 6) is on `3.3V_GNSS`, the rail GPIO21 switches off through U5. When the rail drops, the Teseo loses ephemeris and RTC. Every power-up is a cold start (30 s or more) instead of a hot start (about 1 s).
- U5 EN is driven only by GPIO21. The LDO actually ordered (see 1.9) is a TLV70033, whose EN pin has no internal pull (enable pin current 0.04 uA). Until the RP1 is configured, the GNSS rail is undefined.
- The Teseo-LIV4F has a **10 uA standby** mode entered by command and left through WakeUp or PRG. Tracking draws 48.8 mA.

**Fix, preferred.** Tie U5 EN to its IN (always on), use Teseo standby for power saving, and free GPIO21. Hot-start is preserved because VCC and VBAT stay up.

**Fix, minimal.** Keep GPIO21 but add a 100 k pull-down on EN, and feed Teseo VBAT from `+3V_CHRG` once that rail is 3.3 V (finding 1.3). The datasheet VBAT minimum is 3.0 V, so the current 3.0 V rail is too marginal for this.

### 1.7 RISK. BQ25895 capacitors are under the datasheet minimum after DC bias

The parts fitted are Murata GRM188R61E106KA3D (10 uF, 0603, 25 V, X5R). A 0603 10 uF loses roughly 30 % to 40 % of its capacitance at 4 V to 5 V bias (**estimate**, check the Murata SimSurfing curve for the exact part).

```
Node   Fitted              Effective (est.)   Datasheet requirement
PMID   C3 10u + C4 0.1u    ~6-7 uF            >= 8.2 uF  (pin table; 8.2 uF for 3-5 A charging)
SYS    C8 + C9 = 2 x 10u   ~13-14 uF          20 uF      ("Connect a 20uF closely to the SYS pin")
BAT    C10 10u             ~7 uF              10 uF      ("Connect a 10uF closely to the BAT pin")
```

The datasheet also states the internal compensation expects **1 uH and a minimum of 20 uF** on SYS. L1 is 1.0 uH, so SYS capacitance is the only gap.

**Fix.** Use 22 uF 0805 X5R on PMID and BAT, and two 22 uF 0805 on SYS. Or add a third 10 uF 0603 at each node.

### 1.8 RISK. TS divider sits 1.75 % from the "hot" threshold

R12 = R13 = 10 k from REGN to TS to GND gives TS = 50 % of REGN with no thermistor.

BQ25895 thresholds (percent of REGN): cold above **73.25 %**, hot to start charging below **48.25 %**, hot during charge below **44.75 %**. The 50 % point is 1.75 % above the start threshold. Two 1 % resistors can move the ratio by about 1 %, and the threshold itself has ±0.5 %. It will usually work, but it is a margin measured in tenths of a percent.

The datasheet example with a 103AT thermistor sits at about 59 % at 25 °C (RT1 = 5.21 k, RT2 = 29.87 k).

**Fix.** For the no-thermistor build, use R12 = 6.8 k and R13 = 10 k (59.5 %). For the thermistor build, use the datasheet values. The schematic note about this names "R13 and R14"; the parts on the TS node are R12 and R13, and R14 is the fuel-gauge ALRT pull-up. Fix the note.

### 1.9 HYGIENE. Value, part number and README mismatches

```
Ref   Value field           Mouser field / reality              Note
U5    TLV773_SOT353         595-TLV70033DCKRG4 (TLV70033)       Different family. Pinout happens to match. Pick one.
D5    SM15T36CA             511-ESDL031-1BF4                    SM15T36CA is a 1500 W SMC TVS; the BOM part is a
                                                                low-capacitance ESD diode. Fix the value so the RF
                                                                path is not built with the wrong part.
U18   RT9742GGJ5 / NCP380   863-NCP380HSN10AAT1G                Two parts in one value. NCP380 pinout matches the symbol.
                                                                Remove the RT9742 text.
U11   BMP581                                                    README says BMP390. Address is 0x47 (SDO high).
LS1   CMT-0502-03-SMT-TR    179-CMT-0502-03SMTTR                README says MLT-8530 with 100 ohm gate R. Board has 180 ohm.
R15   750k                                                      README says 732k. 750k gives 5.1 V (schematic note agrees).
Net   Fuel_G                                                    This net is the battery positive terminal. Name it BAT+.
Note  "Vbat comes straight from battery pack" (CM5_GPIO sheet)  It comes from U3 via the D4 diode-OR.
```

### 1.10 IMPROVE. The +3V3 rail budget is tight

CM5 datasheet: CM5_3.3V output is **300 mA per pin, 600 mA total**, and it is off whenever the module is off. KB-01 ties pins 84 and 86 together, which is correct.

Loads on +3V3:

```
Display J1 pin 22    Waveshare 3.5" DSI LCD (E): 3.3 V, 150 mA
Buzzer LS1           110 mA average at rated drive (datasheet), 275 mA peaks (3.3 V / 12 ohm coil)
microSD via U18      up to 100 mA, 200 mA write peaks (CM5 Lite only)
Sensors              BMI270 + BMP581 + SHT40 + LIS2MDL: under 5 mA
Wheel sensor J9      DRV5023: about 3 mA plus pull-up
LEDs D1, D2, D9      about 4 mA
Pull-ups             under 5 mA
                     ----------------------------------------
Worst case           about 480-550 mA while beeping during an SD write   (estimate)
```

It fits, barely. Options: run the buzzer from a rail that is not the CM5 regulator, or accept and measure. Do not power anything else from +3V3.

### 1.11 RISK. Buzzer drive current through Q2

CMT-0502-03: rated 3 Vo-p, operating 2 V to 4 V, coil 9 to 15 ohm, 110 mA at rated drive. With the FET on, the coil sees 3.3 V, so the peak is about 275 mA. Q2 is a 2N7002A. Small-signal 2N7002 variants are rated between 115 mA and 340 mA continuous depending on vendor, with RDS(on) of several ohms at VGS = 3.3 V.

**Fix.** Use a logic-level FET with RDS(on) under 100 mohm (AO3400A, DMG3404, SI2302). It costs the same, drops less voltage across the FET, and removes the current-rating question. D9 (1N4148W) as flyback is fine.

### 1.12 RISK. Wheel-sensor jack J9: hot-plug short and no protection

J9 is a 3.5 mm TRS jack wired as: ring = +3V3, tip = GND, sleeve = signal to CAM_GPIO1.

- During plug insertion the jack's spring contacts slide along the plug and can bridge ring (+3V3) to tip (GND) through the plug body. That is a dead short on the CM5's 3.3 V regulator for a few milliseconds.
- The signal is on the sleeve, which is the plug barrel and the part the user touches. No ESD device, no RC filter, on a line that goes to an external cable on a bicycle.

**Fix.** Put +3V3 through a 47 to 100 ohm series resistor (the sensor draws about 3 mA, so the drop is negligible) or a small PTC. Add an ESD diode on the signal and a 1 k series resistor into the GPIO. Consider the conventional TRS use: tip = signal, ring = power, sleeve = GND, so the barrel is grounded and shields the cable.

### 1.13 IMPROVE. USB-C source current is invisible to both chips

- The BQ25895 detects the source with BC1.2 on D+/D-. It never sees the USB-C CC lines.
- The CM5's CC1/CC2 pins are unconnected. On the official IO board they go straight to the USB-C connector with no external Rd, and the CM5 negotiates 5 A itself. KB-01 cannot do that because the CM5 is not powered from VBUS and the external 5.1 k Rd (R6, R7) must stay for charging a dead battery.
- A USB-C PD charger on a C-to-C cable often leaves D+/D- open. The BQ25895 then classifies it as an unknown adapter and defaults to a low input current.

**Fix in software, no hardware change.** After VBUS_GD, write IINLIM to the value you want (up to the 2.67 A the ILIM pin allows) and enable ICO and VINDPM. VINDPM throttles if the source sags, so over-asking is safe. Document this in the firmware plan.

### 1.14 RISK. 5 V rail margin at end of discharge

TPS61022: valley current limit 6.5 A minimum, 8 A typical. With L = 1 uH and about 1 MHz switching:

```
Battery 3.0 V   D = 0.40, ripple 1.2 A, input avg ~7.1 A  ->  ~19.5 W  ->  3.9 A at 5 V   (estimate, 92 % eff.)
Battery 3.4 V   D = 0.32, ripple 1.1 A, input avg ~7.0 A  ->  ~22 W    ->  4.4 A at 5 V
```

Loads on 5 V: CM5 up to 2.5 A per its datasheet power budget, NVMe about 0.8 A referred to 5 V, GNSS LDO, display and sensors through the 3.3 V regulator. Peak around 3.5 A (**estimate**).

It fits above 3.0 V. Set the software low-battery cutoff at 3.3 V cell voltage rather than running to the BQ25895 SYSMIN, and keep the NVMe in a low-power state when not logging.

### 1.15 HYGIENE. ERC noise that hides real errors

From the netlist:

- **40 pins carry both a no-connect flag and a label or wire.** 38 on the CM5 (HDMI0/1, USB3-0/1, CC1/CC2, and others), 2 on the DNP Teseo-LIV3F. KiCad reports each as an error.
- **54 leftover nets** with one pin: HDMI, USB3, Ethernet TRD, DPHY1 to J13. ROUTING.md already says to delete them and J13.
- **Nets with power-input pins and no power-output pin:** `+3V_CHRG` (the U3 OUT pin is typed as power input in the symbol), `Vsys`, `M.2_3v3`, `VBUS`, and the LDO input node at D4. Three PWR_FLAG symbols exist. Confirm in ERC that all five nets are covered.
- **Single-pin labelled nets** on live pins: PWM, TACHO, VBUS_EN, ETH_LEDG, ETH_LEDY, CC1, CC2, +1.8v. Replace the label with a no-connect flag or leave the label and delete the flag, not both.
- **DNP GNSS front-end** (U7 Teseo-LIV3F, U8 MAX2659, FL1, J7, D7, C28 to C33, L3, L4, R20). It is excluded from the board but still in the netlist, so it adds nets like `GNSS_SCL`, `RF_IN`, `VCC_RF` with no on-board pins. Move it to a clearly marked "alternative front-end" sheet or delete it.

---

## 2. Sheet-by-sheet walk-through

### 2.1 battery_charger.kicad_sch

Checked against the BQ25895 datasheet pin table and typical application.

```
OK    VBUS 1 uF (C5).  BTST 47 nF (C7).  REGN 4.7 uF 16 V (C12).  L1 1.0 uH XAL5030 (Isat well above 5 A).
OK    OTG tied to GND. No boost mode, so PMID needs only 8.2 uF (see 1.7).
OK    DSEL pull-up 10 k to a logic rail (R10). OE of U2 tied low (always enabled).
OK    STAT LED D3 via R5 2.21 k to Vsys. STAT is open-drain, 2.21 k gives about 1 mA.
OK    QON: SW2 to GND. Internal pull-up. Short press exits ship mode. With VBUS absent, a press of
      tQON_RST length (about 10 s) turns the BATFET off for a fraction of a second and back on.
      That is a hard power cycle of the CM5. Useful as a recovery button, but it will corrupt an
      open NVMe write. Document it.
OK    CE pin: R11 10 k pull-down, charging enabled unless GPIO17 drives high. Can be tied low and
      controlled by REG03 CHG_CONFIG instead, which frees GPIO17 (see PIN_SWAP_PROPOSAL.md).
OK    INT (R8) and ALRT (R14) pulled up to +3V_CHRG so they work while the CM5 is off. Note that
      this back-feeds an unpowered RP1 pin through 10 k. About 0.3 mA, harmless, but pull-ups to
      +3V3 would remove the question if you do not need the interrupts while off.
OK    MAX17048: CELL and VDD on the battery node, QSTRT and CTG to GND, 0.1 uF decoupling.
OK    USB-C: CC1/CC2 5.1 k Rd (R6, R7). Sink only, 5 V only. VBUS to BQ25895 (22 V tolerant).
OK    ILIM R9 133 ohm -> 2.4 A to 2.9 A input ceiling. Matches a 5 V 3 A source.
OK    D4 BAT54-05W diode-OR (two anodes, common cathode) so +3V_CHRG lives from VBUS or battery.
BUG   D+/D- crossed at U2 (1.1).
RISK  U2 VCC 3.0 V (1.3).  Caps (1.7).  TS divider (1.8).  J4 connector (1.2).
NOTE  "Ship mode = zero quiescent" in the README is not quite true: MAX17048, U3, the mux and the
      CM5 RTC all hang on the battery side of the BATFET. About 30-40 uA total (estimate).
      For a 10 Ah cell that is decades, so it does not matter, but say so in the README.
NOTE  U3 is a 3.0 V LDO feeding CM5 VBAT. CM5 VBAT accepts 2.5 V to 3.5 V and must never be
      trickle-charged by the CM5. Keep rtc_bbat_vchg unset in config.txt.
```

### 2.2 5v_boost_conv.kicad_sch

Checked against the TPS61022 datasheet.

```
OK    VREF 0.6 V. R15 750 k / R16 100 k -> 5.1 V. In the CM5 4.75 V to 5.25 V window.
OK    L2 1 uH (datasheet range 0.33 uH to 2.9 uH). XAL7030-102, 21.8 A saturation, 5 mohm.
OK    Cin 2 x 22 uF + 0.1 uF.  Cout 4 x 22 uF 0603 + 47 uF 1206. Datasheet asks for at least
      30 uF for 3 A loads; after DC-bias derating there is roughly 70 uF here (estimate).
OK    EN tied to VIN (Vsys). MODE to GND: auto PFM, which is right for battery life.
NOTE  Because EN is tied to VIN, the CM5 5 V rail is live whenever the BATFET is on. A CM5 that
      has been "shut down" still draws 3 mA (PMIC_ENABLE high) or 1.3 mA (PMIC_ENABLE low) per
      its datasheet, plus the boost quiescent. Set POWER_OFF_ON_HALT=1 in the bootloader EEPROM
      so halt turns the PMIC off, and use BQ25895 ship mode for storage.
RISK  End-of-discharge current (1.14).
```

### 2.3 gnss.kicad_sch

Checked against the Teseo-LIV4F datasheet (pinout table, supply table).

```
OK    VCC and VBAT 3.0 V to 3.63 V. 3.3V_GNSS rail from U5 is in range.
OK    Decoupling on 3.3V_GNSS: 100 nF + 1 uF + 10 uF.  U5 input 1 uF from +5V.
OK    UART crossover: CM5 GPIO14 TXD -> U6 pin 3 UART-RX, U6 pin 2 UART-TX -> GPIO15 RXD.
OK    RESETn on GPIO16, WakeUp on GPIO20. Datasheet: leave floating if unused. Driven here.
OK    I2C_SDA/SCL (16, 17), PRG (18), Reserved (7, 13, 15) left floating, as the datasheet says.
OK    VCC_RF (14) is an antenna supply output equal to VCC, with short-circuit protection.
      Unconnected is correct for a passive antenna.
OK    Built-in LNA and SAW. A passive antenna can go straight to RF_IN. If an active antenna is
      ever used, it needs a bias-T from VCC_RF: an inductor into the RF line and a DC block
      toward the module. A DNP footprint pair costs nothing now.
OK    PPS: R18 4.7 k into Q1 base with R19 10 k to GND, R17 330 ohm LED. About 4 mA LED current.
      No CM5 pin sees PPS (see PIN_SWAP_PROPOSAL.md).
OK    D5 ESD on the RF line before the connector. Keep it in-line, no stub (ROUTING.md).
BUG   Antenna plug vs J15 SMA (1.4).
IMPR  VBAT backup and EN pull (1.6).
HYG   D5 and U5 value fields (1.9). DNP LIV3F front-end (1.15).
```

### 2.4 sensors.kicad_sch

```
OK    BMI270 4-wire SPI: CSB GPIO8, SCX GPIO11, SDX GPIO10, SDO GPIO9. VDD and VDDIO on +3V3.
      ASDx, ASCx, OCSB, OSDO left open. The BMI270 datasheet lists "DNC" as valid for all
      four in primary-SPI mode (OCSB has an internal pull-up). INT1 -> GPIO23, INT2 -> GPIO26.
OK    BMP581 in I2C mode: CSB high, SDO high -> address 0x47. INT -> GPIO25. Three VSS to GND.
OK    LIS2MDL in I2C mode: CS high -> 0x1E. C1 220 nF on pin 5 (the schematic note about
      placement and ESR is from the datasheet). DRDY -> GPIO24. NC pins open.
OK    SHT40-AD1B (from the Mouser field) -> address 0x44. 100 nF decoupling.
OK    I2C2 pull-ups R1/R2 4.7 k on the top sheet. Fine for 100 kHz and 400 kHz with this
      bus length. Go to 2.2 k if you push BMP581 to 1 MHz.
OK    Decoupling: nine 100 nF and one 10 uF spread across the four sensors.
RISK  SHT40 and BMP581 placement (1.5).
RISK  J9 jack (1.12).
NOTE  J10 "DRV5023AJ" is a second 3.5 mm jack footprint, excluded from board, pads unconnected.
      The wheel sensor really enters through J9. Delete J10 or turn it into a note.
NOTE  LIS2MDL is 76 mm from the buzzer magnet and 88 mm from the inductors. Good. Check its
      distance to the steel M.2 standoff and screw (M1, M2). Under 10 mm gives a large
      hard-iron offset. Use a brass or nylon standoff if it is close.
NOTE  CAM_GPIO1 (wheel pulse) is RP1 GPIO35 with an internal 15 k pull-up on the CM5, and the
      CM5 drives it low during boot. With R25 10 k the effective pull-up is 6 k. Harmless for an
      open-drain sensor, but a proper header GPIO is easier to use (PIN_SWAP_PROPOSAL.md).
```

### 2.5 ui.kicad_sch

```
OK    Encoder SW3 (Bourns PEC12R-4220F-S12): A -> GPIO12, B -> GPIO13, C and MP to GND.
      10 k pull-ups and 100 nF give a 1 ms RC, which is right for a mechanical encoder.
OK    Encoder push S1 -> 1 k -> GPIO18, buttons SW4 -> GPIO19 and SW5 -> GPIO6, each with 10 k
      pull-up, 100 nF and 1 k series. Pressed = low.
OK    Buzzer: GPIO7 -> 180 ohm -> Q2 gate, 10 k gate pull-down, buzzer between +3V3 and drain,
      D9 1N4148W flyback with cathode on +3V3. Polarity correct.
RISK  Q2 current rating and RDS(on) (1.11).  +3V3 budget (1.10).
IMPR  GPIO7 has no hardware PWM on the RP1 (PIN_SWAP_PROPOSAL.md swap 1).
NOTE  SW4 and SW5 use Kailh Choc key-switch footprints. Fine, just confirm the enclosure
      allows the 1u keycap height.
```

### 2.6 CM5_GPIO.kicad_sch

Checked against the CM5 datasheet pin table and the official IO board netlist.

```
OK    PWR_BUT -> SW1 and J11.14. LED_nACT -> R4 1 k -> D1. LED_nPWR -> R3 1 k -> D2.
      The datasheet says LED_nPWR "needs to be buffered", but the official IO board drives its
      LED through 1 k exactly like this. Keep it, and expect a dimmer LED.
OK    J11 debug header: nRPIBOOT, EEPROM_nWP, SYNC_OUT, USB_OTG_ID, PMIC_ENABLE, PWR_BUT, GND.
      Same as the IO board.
OK    GPIO_VREF (78) on +3V3 -> 3.3 V GPIO levels.
OK    SD card: J14 wired to SD_CLK/CMD/DAT0-3, U18 load switch on SD_PWR_ON with C58 10 uF.
      R36 10 k pull-up is redundant (the CM5 has an internal 4.53 k) but harmless.
      SD_VDD_Override open = SD card mode. DET_A/DET_B unconnected = no card detect.
RISK  The SD interface exists only on CM5 Lite. On an eMMC CM5, J14, U18, C58, R36 are dead
      parts. Decide the variant. On CM5 Lite, NVMe boot needs BOOT_ORDER set in the EEPROM.
OK    BT1, C1, C2 (RTC coin cell) DNP. CM5 VBAT comes from +3V_CHRG instead, which is the
      better choice for a device with a big battery. RTC draw is 1.7 uA to 6 uA.
OK    J2 (WiFi/BT disable) DNP; both pins float, radios stay enabled.
HYG   R37/R38 2.2 k pull-ups on ID_SD/ID_SC go to J13, which is being deleted. They then become
      the pull-ups for the spare GPIO0/GPIO1.
HYG   PWM, TACHO, ETH_LEDG, ETH_LEDY, CC1, CC2, +1.8v carry a label but connect to nothing
      (1.15). CC1/CC2 unconnected is fine; the CM5 datasheet allows it.
```

### 2.7 CM5_high_speed.kicad_sch

```
OK    DSI0: DPHY0 clock and four data lanes to J1 (Hirose FH12-22S). Pin map matches the
      official IO board DISP connector. SCL0/SDA0 to J1 pins 20/21. J1 pin 22 on +3V3.
OK    The Waveshare 3.5" DSI LCD (E) uses the 22-pin cable directly on CM5, draws 3.3 V 150 mA,
      is 640 x 480 with a Goodix GT911 touch controller on the connector I2C. Overlay is
      dtoverlay=waveshare_35DSI,35E,dsi0 (the wiki default says dsi1; KB-01 uses DSI0).
      Its backlight has no brightness control. For a sunlight device, check that the fixed
      backlight is bright enough before committing to this panel.
OK    USB2: CM5 pins 103/105 to the mux port 2. Peripheral mode via dwc2 overlay.
OK    PCIe sideband: nRST, nCLKREQ, nWAKE straight to J8, PCIE_PWR_EN to U10 with 100 k
      pull-down. Identical to the IO board.
HYG   J13 (MIPI1 22-pin), HDMI0/1, USB3-0/1 nets: delete (ROUTING.md, 1.15).
```

### 2.8 pcie-nvme.kicad_sch

Compared part by part with the IO board `PCIe-M2.kicad_sch`: AP3441SHE-7B buck, 2.2 uH, 10 k / 2.2 k feedback (0.6 V reference -> 3.33 V), 4.7 nF feed-forward, 100 k enable pull-down, 2 x 10 uF in, 4 x 10 uF + 100 nF out, ASEK 32.768 kHz oscillator on SUSCLK, 1 k activity LED on DAS/DSS. **Faithful copy. Nothing to change.**

```
OK    Only PCIe lane 0 wired. Lanes 1-3, DEVSLP, PEDET (PCIe when open) unconnected. Correct
      for an M-key 2230 NVMe.
NOTE  U9 oscillator and D8 LED run from M.2_3v3, so they are off until PCIE_PWR_EN. Same as
      the IO board.
NOTE  config.txt will need dtparam=pciex1 (and pciex1_gen=3 if the drive supports it). It is
      not in the README config block yet.
```

### 2.9 KB-01.kicad_sch (top)

```
OK    Eight sub-sheets, hierarchical labels resolve cleanly in the netlist export.
OK    R1/R2 I2C2 pull-ups live here. Consider moving them to sensors.kicad_sch so the bus is
      complete on one sheet.
HYG   23 free-text notes ("Done", "---->", "pull-up res") are working notes. Clean up before
      release.
```

---

## 3. Power tree as drawn

```
USB-C J3 VBUS 5 V
  |
  +--> U1 BQ25895 VBUS --> PMID --> buck --> SYS 3.5-4.4 V --> U4 TPS61022 --> +5V (5.1 V)
  |                                  |                              |
  |                                  BATFET                         +--> CM5 (5V in, up to 2.5 A)
  |                                  |                              |     +--> CM5_3.3V 600 mA max --> sensors, UI, display, SD switch, J9
  |                                  BAT <--> J4 --> cell           |     +--> CM5_1.8V (unused)
  |                                  |                              +--> U5 TLV70033 3.3 V --> Teseo (GPIO21 enable)
  |                                  +--> IC1 MAX17048              +--> U10 AP3441 3.3 V --> NVMe, U9 (PCIE_PWR_EN)
  |                                  |
  +--> D4 diode-OR <-----------------+
         |
         +--> U3 TLV70430 3.0 V --> +3V_CHRG --> CM5 VBAT (RTC), U2 mux VCC, R8/R10/R14 pull-ups
```

Rails that stay alive in ship mode: none (BATFET open kills SYS and +5V). Rails that stay alive with the CM5 shut down: SYS, +5V, +3V_CHRG, 3.3V_GNSS if GPIO21 was left high.

---

## 4. Items that are fine and were checked

- Every I2C device sits on the bus the README says: BQ25895 and MAX17048 on I2C1, BMP581, SHT40 and LIS2MDL on I2C2.
- No I2C address clash: 0x6A and 0x36 on bus 1; 0x47, 0x44 and 0x1E on bus 2.
- BMI270 is alone on SPI0 CE0.
- All sensor interrupt lines land on plain RP1 GPIOs.
- Every unused CM5 high-speed pin is marked no-connect (though also labelled, see 1.15).
- The BQ25895 thermal pad footprint has thermal vias. At 2.7 A input the charger dissipates about 1 W (**estimate**), so the vias matter.
- Boost and charger inductors are far from the magnetometer and the GNSS RF path.
- Power-on defaults are sane: charging enabled, buzzer off (gate pull-down), buttons idle high, GNSS reset released only when GPIO16 is driven.

---

## 5. Suggested order of work

1. Swap D+/D- at U2 (1.1).
2. Replace J4 with a 5 A or better connector (1.2).
3. Change U3 to 3.3 V, then feed Teseo VBAT from it or keep the Teseo always on (1.3, 1.6).
4. Populate the U.FL socket J6 for the FXP611 antenna, or change the antenna (1.4).
5. Move or slot the SHT40, vent the BMP581 (1.5).
6. Upsize PMID, SYS and BAT capacitors (1.7). Re-centre the TS divider (1.8).
7. Fix the value fields for U5, D5, U18 and the README drift (1.9).
8. Add series protection on J9 power and an ESD diode on the wheel signal (1.12).
9. Swap Q2 for a low RDS(on) FET (1.11).
10. Delete J13, the leftover nets and the DNP LIV3F block. Fix the no-connect flags and PWR_FLAGs. Run ERC until it is clean (1.15).
11. Apply the GPIO changes in PIN_SWAP_PROPOSAL.md while the labels are being touched anyway.
12. Update config.txt in the README: force_eeprom_read=0, dtparam=pciex1, the dsi0 overlay parameter, and POWER_OFF_ON_HALT in the EEPROM config.

After steps 1 to 11, run ERC in KiCad. This review was done from the netlist and cannot replace it.
