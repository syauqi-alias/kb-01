# KB-01 GPIO Pin Swap Proposal

Status: **proposal only**. Nothing in the schematic has been changed.

This document lists pin swaps that make better use of the CM5 GPIOs. It was derived from the KiCad netlist export of `KB-01_kicad/KB-01/KB-01.kicad_sch` on 2026-09-16 and from the RP1 alternate-function table for Raspberry Pi 5 / CM5. See `KB-01_kicad/KB-01/KB-01_CM5_pin_map.xlsx` for the current pin-by-pin map.

The board is barely routed, so all of these are label changes in the schematic today.

---

## The pin budget is the real constraint

The RP1 gives you GPIO0 to GPIO27. That is 28 pins.

The current design uses 26. Adding the two signals that are missing today, wheel pulse and PPS, uses all 28. So every swap below also tries to free a pin.

```
Fixed by function    2/3 I2C1   4/5 I2C2   8-11 SPI0   14/15 UART0     12 pins
PWM-capable          12  13  18  19                                    (14/15 taken by UART)
I2S block            18  19  20  21                                    (only I2S option)
Free today           0   1     (after J13 goes; both have 2.2k pull-ups)
Missing a GPIO       wheel pulse (on CAM_GPIO1)   PPS (LED only)
```

RP1 boot defaults worth knowing:

- GPIO0 to GPIO8 come up with a weak **pull-up**.
- GPIO9 to GPIO27 come up with a weak **pull-down**.
- Hardware PWM (PWM0) exists only on GPIO12, 13, 14, 15, 18, 19.
- I2S exists only on GPIO18, 19, 20, 21.

---

## Swap 1. Buzzer to a hardware PWM pin

**Problem.** GPIO7 has no PWM. The buzzer needs a software-timed square wave. On a PREEMPT_RT system that steals a core or jitters the tone.

**Swap.** Buzzer to **GPIO18** (PWM0 channel 2). Encoder push switch to **GPIO7**.

```
before                         after
GPIO7  --180R--> Q2 gate       GPIO18 --180R--> Q2 gate   (pwmchip, sysfs or pwm-gpio)
GPIO18 --1k----> SW3 push      GPIO7  --1k----> SW3 push
```

- **Boot behaviour improves too.** A button wants a pull-up, so GPIO7 suits it. A FET gate wants a pull-down, so GPIO18 suits it. Today the gate sits on a pull-up pin and only R35 (10k to GND) keeps it quiet.
- **Software.** Use `dtoverlay=pwm,pin=18,func=2` and drive frequency and duty from `/sys/class/pwm/pwmchip*`. Tone changes cost nothing on the CPU.
- **Alternative if you ever want I2S audio.** GPIO18 to 21 is the only I2S block. In that case put the buzzer on **GPIO13** instead and move encoder channel B to GPIO7. Decide this now, since both Teseo control lines already sit on GPIO20 and 21.

Parts involved: R34 (180R gate resistor), R35 (10k gate pull-down), Q2 (2N7002), LS1 (buzzer), SW3 pin S1, R31 (1k series), R28 (10k pull-up), C53 (100nF).

---

## Swap 2. Wheel sensor off CAM_GPIO1

**Problem.** CAM_GPIO1 (CM5 pin 100) is a camera control line, claimed by the camera regulator node in the device tree. It is not on the RP1 header bank. Reaching it means a device-tree overlay and a different gpiochip. The highest-priority interrupt on the board lands on the hardest pin to use.

**Swap.** Wheel pulse to **GPIO0**. Once J13 is deleted, GPIO0 has nothing on it except R37, a 2.2k pull-up to +3V3. The open-drain DRV5023 only needs a pull-up, so R37 does the job and R25 (10k) becomes redundant. 2.2k gives faster edges at about 1.5 mA sink, well inside the DRV5023 rating.

```
J9 sleeve ----+---- GPIO0
              |
             R37 2.2k
              |
             +3V3
```

- **GPIO0 boots with a pull-up.** The sensor line idles high. No false pulse while software starts.
- **HAT EEPROM probe.** The firmware briefly probes I2C0 on GPIO0/1 at boot. A hall sensor holding the line low just means "no EEPROM". Add `force_eeprom_read=0` to `config.txt` to skip the probe entirely.
- **Bonus.** RP1 PIO can count and timestamp edges on any header GPIO with zero CPU involvement. That gives jitter-free wheel timing without an RT interrupt at all.

Parts involved: J9 (3.5 mm jack, sleeve = signal, ring = +3V3, tip = GND), R25 (10k, remove), R37 (2.2k, keep), J13 (remove per ROUTING.md).

---

## Swap 3. Give PPS a GPIO

**Problem.** The Teseo PPS output (U6 pin 4) only drives Q1 and the D6 fix LED. The CM5 never sees it. That loses sub-microsecond timestamps for GNSS ground truth and for chrony time discipline. For training a dead-reckoning model, sample timing against GNSS time matters.

**Swap.** Tie BQ25895 CE# low and free **GPIO17** for PPS. Charge enable and disable still work through I2C: register REG03, bit CHG_CONFIG. The 10k pull-down R11 already holds CE# low, so this is only a wire removal.

```
Teseo PPS --+--4.7k-- Q1 base -- D6 LED   (keep)
            |
            +--1k---- GPIO17             (new, pps-gpio)
```

- **Software.** `dtoverlay=pps-gpio,gpiopin=17` gives `/dev/pps0`. Point chrony at it with the NMEA stream as the coarse source.
- **Why not GPIO1.** It works, but GPIO1 is I2C0 SCL during the EEPROM probe. The firmware would pull the Teseo output low for a moment. GPIO17 avoids that. GPIO1 then stays as the only true spare.

Parts involved: U1 pin 9 (CE#), R11 (10k pull-down, keep), R18 (4.7k), Q1 (MMBT3904), D6 (LED), new 1k series resistor.

---

## Resulting map

```
GPIO0   wheel pulse         was ID_SD (J13, leftover)
GPIO1   spare               was ID_SC (J13, leftover)
GPIO7   encoder push        was buzzer
GPIO17  GNSS PPS            was BQ25895 CE# (now tied low, control via I2C)
GPIO18  buzzer PWM0_CH2     was encoder push
everything else unchanged
```

Full map after the swaps:

```
GPIO0    wheel pulse (J9 sleeve, R37 pull-up)        in,  edge IRQ / PIO
GPIO1    spare (2.2k pull-up)                         -
GPIO2    I2C1 SDA  BQ25895 0x6A, MAX17048 0x36        bidir
GPIO3    I2C1 SCL                                     bidir
GPIO4    I2C2 SDA  BMP581 0x47, SHT40 0x44, LIS2MDL 0x1E   bidir
GPIO5    I2C2 SCL                                     bidir
GPIO6    button SW5                                   in,  active low
GPIO7    encoder push SW3.S1                          in,  active low
GPIO8    SPI0 CE0   BMI270                            out
GPIO9    SPI0 MISO                                    in
GPIO10   SPI0 MOSI                                    out
GPIO11   SPI0 SCLK                                    out
GPIO12   encoder A                                    in
GPIO13   encoder B                                    in
GPIO14   UART0 TXD  -> Teseo RX                       out
GPIO15   UART0 RXD  <- Teseo TX                       in
GPIO16   Teseo RESET#                                 out
GPIO17   GNSS PPS (pps-gpio)                          in
GPIO18   buzzer PWM0_CH2                              out
GPIO19   button SW4                                   in,  active low
GPIO20   Teseo WAKEUP                                 out
GPIO21   3.3V_GNSS LDO enable (U5)                    out
GPIO22   MAX17048 ALRT#                               in,  active low
GPIO23   BMI270 INT1                                  in
GPIO24   LIS2MDL DRDY                                 in
GPIO25   BMP581 INT                                   in
GPIO26   BMI270 INT2                                  in
GPIO27   BQ25895 INT#                                 in,  active low
```

Every other assignment already sits on the right kind of pin. I2C1, I2C2, SPI0 and UART0 are on their fixed alt-function pins. Sensor interrupts, charger interrupt and Teseo control lines are on plain GPIOs, which is correct.

---

## Related changes that are not pin swaps

- **Teseo backup power.** Teseo VBAT (U6 pin 6) is on 3.3V_GNSS, the rail GPIO21 switches. Cutting the LDO wipes the ephemeris and RTC. Every power-up becomes a cold start, 30 seconds or more, instead of a hot start under a second. Feed VBAT from +3V_CHRG, the always-on 3.0V rail from U3, if it fits the LIV4F VBAT range in the datasheet.
- **GPIO21 pull.** RP1 boots GPIO21 with a weak pull-down, so the GNSS LDO stays off until software enables it. A 100k pull-down on the board makes this true even before the RP1 is configured.
- **INT and ALRT pull-ups.** GPIO27 (R8) and GPIO22 (R14) are pulled up to +3V_CHRG, which is alive when the CM5 is off. That back-feeds an unpowered GPIO through 10k. Harmless at about 0.3 mA, but pulling up to +3V3 instead removes the question.
- **Optional pin saver.** MAX17048 ALRT on GPIO22 can be polled over I2C once a second. That frees a second spare if one is ever needed.

None of this changes the CM5 IO board copy for DSI, PCIe or USB. Those are fixed high-speed pins.

---

## Checklist if the swaps are applied

- [ ] Rename net labels in `ui.kicad_sch` (buzzer, encoder push) and `CM5_GPIO.kicad_sch`
- [ ] Move J9 sleeve from `CAM_GPIO1` to `GPIO0`; delete R25
- [ ] Remove the GPIO17 wire from U1 CE#; leave R11 in place
- [ ] Add 1k from `GNSS_PPS` to `GPIO17` in `gnss.kicad_sch`
- [ ] Delete J13, R37 stays on GPIO0, R38 stays on GPIO1 as the spare pull-up
- [ ] Update `README.md` bus map and `config.txt` block: `force_eeprom_read=0`, `dtoverlay=pwm,pin=18,func=2`, `dtoverlay=pps-gpio,gpiopin=17`
- [ ] Update `KB-01_kicad/KB-01/kb-01 pin assigment.xlsx` and regenerate `KB-01_CM5_pin_map.xlsx`
- [ ] Run ERC in KiCad
