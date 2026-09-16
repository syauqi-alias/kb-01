"""One-sheet CM5 pin map for firmware work. Values verified against the KiCad netlist export (2026-09-16)."""
import sys
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

OUT = sys.argv[1]

H = ["Bus / function", "GPIO (BCM)", "CM5 pin #", "CM5 pin name", "Dir (CM5 view)",
     "Device ref", "Device part", "Device pin", "Signal", "Level / pull-up / series R",
     "I2C addr / Linux device", "Software notes", "KiCad net"]

# (bus, gpio, cm5pin, cm5name, dir, ref, part, devpin, signal, level, linux, notes, net)
R = [
 # ---------------- I2C1 ----------------
 ("I2C1", "GPIO2", 58, "GPIO2", "Bidir", "U1", "BQ25895 charger", "6 SDA", "SDA", "CM5 built-in 1.8k pull-up (no external)", "0x6A  /dev/i2c-1", "dtparam=i2c_arm=on. 7-bit addr 0x6A fixed.", "/CM5_GPIO/GPIO2"),
 ("I2C1", "GPIO3", 56, "GPIO3", "Bidir", "U1", "BQ25895 charger", "5 SCL", "SCL", "CM5 built-in 1.8k pull-up", "0x6A  /dev/i2c-1", "", "/CM5_GPIO/GPIO3"),
 ("I2C1", "GPIO2", 58, "GPIO2", "Bidir", "IC1", "MAX17048 fuel gauge", "8 SDA", "SDA", "CM5 built-in 1.8k pull-up", "0x36  /dev/i2c-1", "7-bit addr 0x36 fixed. SoC%/V via ModelGauge regs.", "/CM5_GPIO/GPIO2"),
 ("I2C1", "GPIO3", 56, "GPIO3", "Bidir", "IC1", "MAX17048 fuel gauge", "7 SCL", "SCL", "CM5 built-in 1.8k pull-up", "0x36  /dev/i2c-1", "", "/CM5_GPIO/GPIO3"),
 # ---------------- I2C2 ----------------
 ("I2C2", "GPIO4", 54, "GPIO4", "Bidir", "U11", "BMP581 barometer", "4 SDI", "SDA", "R2 4.7k to +3V3", "0x47  /dev/i2c-2", "dtoverlay=i2c2-pi5,pins_4_5. SDO tied to +3V3 -> addr 0x47. CSB tied high -> I2C mode. NOTE: part is BMP581, README says BMP390.", "/CM5_GPIO/GPIO4"),
 ("I2C2", "GPIO5", 34, "GPIO5", "Bidir", "U11", "BMP581 barometer", "2 SCK", "SCL", "R1 4.7k to +3V3", "0x47  /dev/i2c-2", "", "/CM5_GPIO/GPIO5"),
 ("I2C2", "GPIO4", 54, "GPIO4", "Bidir", "U13", "SHT40 temp/humidity", "1 SDA", "SDA", "R2 4.7k to +3V3", "0x44  /dev/i2c-2", "0x44 for SHT40-AD1B; 0x45 if the -BD1B variant is fitted (verify on BOM).", "/CM5_GPIO/GPIO4"),
 ("I2C2", "GPIO5", 34, "GPIO5", "Bidir", "U13", "SHT40 temp/humidity", "2 SCL", "SCL", "R1 4.7k to +3V3", "0x44  /dev/i2c-2", "", "/CM5_GPIO/GPIO5"),
 ("I2C2", "GPIO4", 54, "GPIO4", "Bidir", "U14", "LIS2MDL magnetometer", "4 SDA/SDI/SDO", "SDA", "R2 4.7k to +3V3", "0x1E  /dev/i2c-2", "CS tied to +3V3 -> I2C mode. Addr 0x1E fixed.", "/CM5_GPIO/GPIO4"),
 ("I2C2", "GPIO5", 34, "GPIO5", "Bidir", "U14", "LIS2MDL magnetometer", "1 SCL/SPC", "SCL", "R1 4.7k to +3V3", "0x1E  /dev/i2c-2", "", "/CM5_GPIO/GPIO5"),
 # ---------------- SPI0 ----------------
 ("SPI0", "GPIO8", 39, "GPIO8", "Out", "U12", "BMI270 IMU", "12 CSB", "CE0 (chip select)", "Active low, no external pull", "/dev/spidev0.0", "dtparam=spi=on. SPI mode 0 (or 3), max 10 MHz. First byte of every read is a dummy byte. Power-on: send a dummy CSB pulse to switch BMI270 from I2C to SPI mode.", "/CM5_GPIO/GPIO8"),
 ("SPI0", "GPIO9", 40, "GPIO9", "In", "U12", "BMI270 IMU", "1 SDO", "MISO", "", "/dev/spidev0.0", "", "/CM5_GPIO/GPIO9"),
 ("SPI0", "GPIO10", 44, "GPIO10", "Out", "U12", "BMI270 IMU", "14 SDX", "MOSI", "", "/dev/spidev0.0", "", "/CM5_GPIO/GPIO10"),
 ("SPI0", "GPIO11", 38, "GPIO11", "Out", "U12", "BMI270 IMU", "13 SCX", "SCLK", "", "/dev/spidev0.0", "", "/CM5_GPIO/GPIO11"),
 # ---------------- UART0 ----------------
 ("UART0", "GPIO14", 55, "GPIO14", "Out", "U6", "Teseo-LIV4F GNSS", "3 UART-RX", "TXD (CM5 -> GNSS)", "3.3V logic", "/dev/ttyAMA0", "enable_uart=1. Default 9600 8N1, NMEA out. Use $PSTMSETPAR to raise baud. Disable serial console on this port.", "/CM5_GPIO/GPIO14"),
 ("UART0", "GPIO15", 51, "GPIO15", "In", "U6", "Teseo-LIV4F GNSS", "2 UART-TX", "RXD (GNSS -> CM5)", "3.3V logic", "/dev/ttyAMA0", "", "/CM5_GPIO/GPIO15"),
 # ---------------- GNSS control ----------------
 ("GNSS control", "GPIO16", 29, "GPIO16", "Out", "U6", "Teseo-LIV4F GNSS", "9 RESET#", "Reset", "Active low, no external pull", "libgpiod line 16", "Drive high for normal run. Pulse low >= 1 ms to reset. Set as output-high early in boot.", "/CM5_GPIO/GPIO16"),
 ("GNSS control", "GPIO20", 27, "GPIO20", "Out", "U6", "Teseo-LIV4F GNSS", "5 WAKEUP", "Wake-up", "Active high, no external pull", "libgpiod line 20", "Pulse high to wake Teseo from standby.", "/CM5_GPIO/GPIO20"),
 ("GNSS control", "GPIO21", 25, "GPIO21", "Out", "U5", "TLV773 3.3V LDO (3.3V_GNSS rail)", "3 EN", "GNSS power enable", "Active high, NO pull resistor on the net", "libgpiod line 21", "High = Teseo powered. Floats at boot -> GNSS power state undefined until software drives it. Consider a pull-down/up in hardware.", "/CM5_GPIO/GPIO21"),
 # ---------------- Charger / fuel gauge control ----------------
 ("Charger", "GPIO17", 50, "GPIO17", "Out", "U1", "BQ25895 charger", "9 CE#", "Charge enable", "Active low. R11 10k pull-down -> charging enabled by default", "libgpiod line 17", "Drive high to stop charging. Leave low (or input) for normal charge.", "/CM5_GPIO/GPIO17"),
 ("Charger", "GPIO27", 48, "GPIO27", "In", "U1", "BQ25895 charger", "7 INT#", "Charger interrupt", "Open-drain, R8 10k pull-up to +3V_CHRG. Active low", "libgpiod line 27", "Falling-edge IRQ, 256 us pulse on fault / charge status change. Read REG0B..0C over I2C to clear.", "/CM5_GPIO/GPIO27"),
 ("Fuel gauge", "GPIO22", 46, "GPIO22", "In", "IC1", "MAX17048 fuel gauge", "5 ALRT#", "Low-battery / SoC alert", "Open-drain, R14 10k pull-up to +3V_CHRG. Active low", "libgpiod line 22", "Latched; clear ALRT bit in CONFIG (0x0C) over I2C.", "/CM5_GPIO/GPIO22"),
 # ---------------- Sensor interrupts ----------------
 ("Sensor IRQ", "GPIO23", 47, "GPIO23", "In", "U12", "BMI270 IMU", "4 INT1", "IMU interrupt 1", "No external pull; configure push-pull active-high in BMI270", "libgpiod line 23", "Map data-ready / FIFO watermark here.", "/CM5_GPIO/GPIO23"),
 ("Sensor IRQ", "GPIO26", 24, "GPIO26", "In", "U12", "BMI270 IMU", "9 INT2", "IMU interrupt 2", "No external pull", "libgpiod line 26", "Spare (motion / step / any-motion).", "/CM5_GPIO/GPIO26"),
 ("Sensor IRQ", "GPIO24", 45, "GPIO24", "In", "U14", "LIS2MDL magnetometer", "7 DRDY", "Mag data-ready", "Push-pull active high (default)", "libgpiod line 24", "", "/CM5_GPIO/GPIO24"),
 ("Sensor IRQ", "GPIO25", 41, "GPIO25", "In", "U11", "BMP581 barometer", "7 INT", "Baro interrupt", "No external pull; set polarity/OD in INT_CONFIG", "libgpiod line 25", "", "/CM5_GPIO/GPIO25"),
 # ---------------- User input ----------------
 ("UI - encoder", "GPIO12", 31, "GPIO12", "In", "SW3", "Rotary encoder (Bourns PEC12R)", "A", "Encoder channel A", "R27 10k pull-up to +3V3, C57 100nF to GND (RC debounce). Low when contact closed", "libgpiod line 12", "Quadrature decode A/B on both edges. GPIO12 is also a hardware PWM pin (unused here).", "/CM5_GPIO/GPIO12"),
 ("UI - encoder", "GPIO13", 28, "GPIO13", "In", "SW3", "Rotary encoder (Bourns PEC12R)", "B", "Encoder channel B", "R26 10k pull-up to +3V3, C56 100nF to GND", "libgpiod line 13", "", "/CM5_GPIO/GPIO13"),
 ("UI - encoder", "GPIO18", 49, "GPIO18", "In", "SW3", "Rotary encoder push switch", "S1", "Encoder push", "R31 1k series; R28 10k pull-up to +3V3, C53 100nF. Active low", "libgpiod line 18", "Pressed = 0.", "/CM5_GPIO/GPIO18"),
 ("UI - button", "GPIO19", 26, "GPIO19", "In", "SW4", "Push button", "1", "Button 1", "R32 1k series; R29 10k pull-up to +3V3, C54 100nF. Active low", "libgpiod line 19", "Pressed = 0.", "/CM5_GPIO/GPIO19"),
 ("UI - button", "GPIO6", 30, "GPIO6", "In", "SW5", "Push button", "1", "Button 2", "R33 1k series; R30 10k pull-up to +3V3, C55 100nF. Active low", "libgpiod line 6", "Pressed = 0.", "/CM5_GPIO/GPIO6"),
 ("UI - buzzer", "GPIO7", 37, "GPIO7", "Out", "Q2 -> LS1", "2N7002 N-FET -> CMT-0502-03 magnetic buzzer", "Q2 gate", "Buzzer PWM", "R34 180R series to gate; R35 10k gate pull-down. High = buzzer driven", "libgpiod line 7 (software PWM)", "GPIO7 has NO hardware PWM on Pi5/CM5 (RP1 PWM only on GPIO12/13/14/15/18/19). Use software toggling / timer thread. Buzzer + is on +3V3, D9 1N4148 flyback across it.", "/CM5_GPIO/GPIO7"),
 # ---------------- Wheel speed ----------------
 ("Wheel speed", "CAM_GPIO1", 100, "CAM_GPIO1", "In", "J9", "3.5 mm jack -> DRV5023 hall sensor (off-board)", "S (sleeve)", "Wheel pulse", "R25 10k pull-up to +3V3. Open-drain sensor pulls low per magnet pass. Jack: ring = +3V3, tip = GND", "NOT a header GPIO - see notes", "CAM_GPIO1 = RP1 GPIO35 (CM5 datasheet 2.9.3), 3.3 V, with an internal 15k pull-up on the CM5 and driven low during boot (nEXTRST emulation). Not a header GPIO: free it from the camera device-tree node, then use libgpiod line 35 on the RP1 chip.", "/CM5_GPIO/CAM_GPIO1"),
 # ---------------- SD card ----------------
 ("SD card (SDIO)", "-", 57, "SD_CLK", "Out", "J14", "microSD socket", "5 CLK", "Clock", "", "/dev/mmcblk0", "Only relevant on CM5 Lite (no eMMC). No card-detect: J14 DET_A/DET_B are unconnected.", "/CM5_GPIO/SD_CLK"),
 ("SD card (SDIO)", "-", 62, "SD_CMD", "Bidir", "J14", "microSD socket", "3 CMD", "Command", "", "/dev/mmcblk0", "", "/CM5_GPIO/SD_CMD"),
 ("SD card (SDIO)", "-", 63, "SD_DAT0", "Bidir", "J14", "microSD socket", "7 DAT0", "Data 0", "", "/dev/mmcblk0", "", "/CM5_GPIO/SD_DAT0"),
 ("SD card (SDIO)", "-", 67, "SD_DAT1", "Bidir", "J14", "microSD socket", "8 DAT1", "Data 1", "", "/dev/mmcblk0", "", "/CM5_GPIO/SD_DAT1"),
 ("SD card (SDIO)", "-", 69, "SD_DAT2", "Bidir", "J14", "microSD socket", "1 DAT2", "Data 2", "", "/dev/mmcblk0", "", "/CM5_GPIO/SD_DAT2"),
 ("SD card (SDIO)", "-", 61, "SD_DAT3", "Bidir", "J14", "microSD socket", "2 DAT3/CD", "Data 3", "", "/dev/mmcblk0", "", "/CM5_GPIO/SD_DAT3"),
 ("SD card (SDIO)", "-", 75, "SD_PWR_ON", "Out", "U18", "RT9742 / NCP380 load switch (SD 3.3V)", "4 EN", "SD power enable", "R36 10k pull-up to +3V3 (CM5 also has an internal 4.53k pull-up)", "firmware-controlled", "Driven by the CM5 firmware, not user code. SD interface exists only on CM5 Lite.", "/CM5_GPIO/SD_PWR_ON"),
 # ---------------- PCIe / NVMe ----------------
 ("PCIe x1", "-", "122/124", "PCIe_TX_P/N", "Out", "J8", "M.2 M-key socket (NVMe)", "49/47 PERp0/PERn0", "PCIe TX lane 0", "Diff pair, DP_90_Outer", "/dev/nvme0n1", "Enable with dtparam=pciex1 (and dtparam=pciex1_gen=3 for Gen3) - not yet in README config.txt, verify on target. Lanes 1-3 unconnected.", "/CM5_high_speed/PCIE_TX_P, _N"),
 ("PCIe x1", "-", "116/118", "PCIe_RX_P/N", "In", "J8", "M.2 M-key socket (NVMe)", "41/43 PETn0/PETp0", "PCIe RX lane 0", "Diff pair", "/dev/nvme0n1", "", "/CM5_high_speed/PCIE_RX_P, _N"),
 ("PCIe x1", "-", "110/112", "PCIe_CLK_P/N", "Out", "J8", "M.2 M-key socket (NVMe)", "55/53 REFCLKp/n", "100 MHz ref clock", "Diff pair", "", "", "/CM5_high_speed/PCIE_CLK_P, _N"),
 ("PCIe x1", "-", 109, "PCIe_nRST", "Out", "J8", "M.2 M-key socket", "50 PERST#", "PCIe reset", "Active low", "firmware / pcie driver", "", "/CM5_high_speed/PCIE_nRST"),
 ("PCIe x1", "-", 102, "PCIe_nCLKREQ", "In", "J8", "M.2 M-key socket", "52 CLKREQ#", "Clock request", "Active low", "pcie driver", "", "/CM5_high_speed/PCIE_nCLKREQ"),
 ("PCIe x1", "-", 104, "PCIE_nWAKE", "In", "J8", "M.2 M-key socket", "54 PEWAKE#", "Wake", "Active low", "pcie driver", "", "/CM5_high_speed/PCIE_nWAKE"),
 ("PCIe x1", "-", 106, "PCIE_PWR_EN", "Out", "U10", "AP3441 buck (M.2_3v3 rail)", "7 EN", "NVMe power enable", "R23 pull resistor", "firmware-controlled", "Firmware asserts this to power the M.2 slot. U9 32.768 kHz osc (SUSCLK) is on the same rail.", "/CM5_high_speed/PCIE_PWR_EN"),
 # ---------------- Display ----------------
 ("DSI0 display", "-", "129/127", "MIPI0_C_P/N", "Out", "J1", "22-pin DSI FPC (Waveshare 3.5 in)", "9/8", "DSI clock lane", "Diff pair, DP_100_Outer", "/dev/fb0 or DRM", "dtoverlay=vc4-kms-dsi-waveshare-panel,<size variant> - check the Waveshare wiki for the 3.5 in variant name. LVGL renders to framebuffer.", "/CM5_high_speed/DPHY0_C_P, _N"),
 ("DSI0 display", "-", "117/115", "MIPI0_D0_P/N", "Out", "J1", "22-pin DSI FPC", "3/2", "DSI data lane 0", "Diff pair", "", "", "/CM5_high_speed/DPHY0_D0_P, _N"),
 ("DSI0 display", "-", "123/121", "MIPI0_D1_P/N", "Out", "J1", "22-pin DSI FPC", "6/5", "DSI data lane 1", "Diff pair", "", "", "/CM5_high_speed/DPHY0_D1_P, _N"),
 ("DSI0 display", "-", "135/133", "MIPI0_D2_P/N", "Out", "J1", "22-pin DSI FPC", "12/11", "DSI data lane 2", "Diff pair", "", "", "/CM5_high_speed/DPHY0_D2_P, _N"),
 ("DSI0 display", "-", "141/139", "MIPI0_D3_P/N", "Out", "J1", "22-pin DSI FPC", "15/14", "DSI data lane 3", "Diff pair", "", "", "/CM5_high_speed/DPHY0_D3_P, _N"),
 ("DSI0 display", "-", 80, "SCL0", "Bidir", "J1", "22-pin DSI FPC", "20", "Display I2C SCL (touch / panel ctrl)", "", "i2c-10 style (VideoCore / CSI-DSI I2C)", "This is the camera/display I2C0, owned by firmware. Not the 40-pin I2C0 (GPIO0/1).", "/CM5_high_speed/SCL0"),
 ("DSI0 display", "-", 82, "SDA0", "Bidir", "J1", "22-pin DSI FPC", "21", "Display I2C SDA", "", "", "", "/CM5_high_speed/SDA0"),
 # ---------------- USB ----------------
 ("USB 2.0", "-", 105, "USB2_P", "Bidir", "U2", "TS3USB30E mux ch.2 -> J3 USB-C", "2 D2+", "USB D+", "Diff pair, DP_90_Outer", "dwc2 gadget", "dtoverlay=dwc2,dr_mode=peripheral. Mux SEL is driven by BQ25895 DSEL (hardware, no GPIO). Use configfs gadget (mass storage / MTP) for GPX transfer.", "/Battery_charger/MUX_D+"),
 ("USB 2.0", "-", 103, "USB2_N", "Bidir", "U2", "TS3USB30E mux ch.2 -> J3 USB-C", "6 D2-", "USB D-", "Diff pair", "dwc2 gadget", "", "/Battery_charger/MUX_D-"),
 # ---------------- CM5 housekeeping ----------------
 ("CM5 housekeeping", "-", 92, "PWR_BUT", "In", "SW1", "Right-angle tact button (+ J11.14)", "1", "Power button", "Active low (to GND)", "firmware", "Firmware: short press = wake / shutdown request (generates a KEY_POWER event).", "/CM5_GPIO/PWR_BUT"),
 ("CM5 housekeeping", "-", 95, "LED_nPWR", "Out", "D2", "Red LED via R3 1k", "K", "Power LED", "Active low (sinks)", "firmware / led PWR", "", "/CM5_GPIO/nPWR_LED"),
 ("CM5 housekeeping", "-", 21, "LED_nACT", "Out", "D1", "Green LED via R4 1k", "K", "Activity LED", "Active low (sinks)", "/sys/class/leds/ACT", "Default trigger mmc0; can be retargeted from software.", "Net-(Module1A-LED_nACT)"),
 ("CM5 housekeeping", "-", 93, "nRPIBOOT", "In", "J11", "2x7 debug header pin 2", "2", "USB boot select", "Short to GND for rpiboot", "", "Jumper to GND to expose eMMC / boot over USB with rpiboot.", "/CM5_GPIO/nRPIBOOT"),
 ("CM5 housekeeping", "-", 99, "PMIC_ENABLE", "In", "J11", "2x7 debug header pin 12", "12", "PMIC enable", "", "", "", "/CM5_GPIO/PMIC_ENABLE"),
 ("CM5 housekeeping", "-", 101, "USB_OTG_ID", "In", "J11", "2x7 debug header pin 10", "10", "USB OTG ID", "", "", "Floating = device mode, consistent with dr_mode=peripheral.", "/CM5_GPIO/USBOTG"),
 ("CM5 housekeeping", "-", 18, "Ethernet_SYNC_OUT", "Out", "J11", "2x7 debug header pin 6", "6", "PTP sync out", "", "", "Unused (no Ethernet PHY on board).", "/CM5_GPIO/SYNC_OUT"),
 ("CM5 housekeeping", "-", 20, "EEPROM_nWP", "Out", "J11", "2x7 debug header pin 4", "4", "EEPROM write-protect", "", "", "", "/CM5_GPIO/EEPROM_nWP"),
 ("CM5 housekeeping", "GPIO0 / GPIO1", "36 / 35", "ID_SD / ID_SC", "Bidir", "J13", "Leftover 22-pin connector (to be removed) + R37/R38 2.2k pull-ups", "21 / 20", "HAT ID EEPROM I2C0", "R37/R38 2.2k pull-ups to +3V3", "/dev/i2c-0 (i2c0-pi5 overlay)", "Spare per README. Free for expansion once J13 is deleted.", "/CM5_GPIO/ID_SD, ID_SC"),
 ("CM5 housekeeping", "-", 97, "CAM_GPIO0", "Out", "J13", "Leftover 22-pin connector (to be removed)", "17", "", "", "", "Dead after J13 is removed.", "/CM5_GPIO/CAM_GPIO0"),
 ("CM5 housekeeping", "-", "89 / 91", "WiFi_nDisable / BT_nDisable", "In", "J2", "1x3 header (DNP, excluded from board)", "1 / 3", "Radio disable", "Pull low to disable", "", "Not populated; radios enabled.", "/CM5_GPIO/WL_nDis, BT_nDis"),
]

NOTES = [
 ("Not wired to the CM5 (relevant for software)", ""),
 ("GNSS PPS (U6 pin 4)", "Goes only to Q1 MMBT3904 -> D6 LED (fix indicator). No CM5 GPIO sees PPS, so no PPS time discipline in software unless a GPIO is added."),
 ("Teseo I2C (U6 pins 16/17)", "Unconnected. Teseo is UART-only on this board."),
 ("Charger DSEL -> USB mux SEL", "Hardware automatic (BQ25895 DSEL drives TS3USB30E S). No GPIO needed for USB data vs. BC1.2 switching."),
 ("Charger TS (thermistor)", "J5 1-pin socket with R12/R13 10k divider from REGN. Not a CM5 pin."),
 ("Wheel speed sensor J10 (DRV5023)", "Symbol is DNP / excluded from board with unconnected pads. The real sensor connector is J9 (3.5 mm jack) on CAM_GPIO1 - see the Wheel speed row."),
 ("No connection at all", "+1.8V out (88/90), CC1/CC2 (94/96), Ethernet LEDs (15/17), FAN_PWM (19), FAN_TACHO (16), VBUS_EN (111), SD_DAT4..7, SD_VDD_Override."),
 ("", ""),
 ("Linux GPIO access", "Pi 5 / CM5: header GPIOs (BCM numbers above) are on the RP1 gpiochip ('pinctrl-rp1', gpiochip0 on recent kernels, gpiochip4 on older). Use libgpiod with the BCM number as line offset. Do not use the legacy /sys/class/gpio numbering."),
 ("Hardware PWM on Pi 5", "RP1 PWM0 channels are on GPIO12, 13, 14, 15, 18, 19 only. The buzzer on GPIO7 must be software-driven."),
 ("Interrupt-capable inputs", "All RP1 GPIOs support edge events via libgpiod. Wheel pulse on CAM_GPIO1 is the exception - see its row."),
 ("Source", "KiCad netlist export of KB-01.kicad_sch (KiCad 10.0.6) on 2026-09-16. I2C addresses and overlay names come from datasheets / Raspberry Pi docs, not from the schematic - verify on hardware."),
]

wb = Workbook()
ws = wb.active
ws.title = "CM5 pin map"

HDR_FILL = PatternFill("solid", fgColor="1F4E78")
HDR_FONT = Font(bold=True, color="FFFFFF")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
BUS_FILL = {
    "I2C1": "DDEBF7", "I2C2": "DDEBF7", "SPI0": "E2EFDA", "UART0": "FFF2CC",
    "GNSS control": "FFF2CC", "Charger": "FCE4D6", "Fuel gauge": "FCE4D6", "Sensor IRQ": "E2EFDA",
    "UI - encoder": "EDEDED", "UI - button": "EDEDED", "UI - buzzer": "EDEDED", "Wheel speed": "F8CBAD",
    "SD card (SDIO)": "F2F2F2", "PCIe x1": "E4DFEC", "DSI0 display": "E4DFEC", "USB 2.0": "DDEBF7",
    "CM5 housekeeping": "FFFFFF",
}

ws.append(H)
for c in range(1, len(H) + 1):
    cell = ws.cell(row=1, column=c)
    cell.fill, cell.font, cell.border = HDR_FILL, HDR_FONT, BORDER
    cell.alignment = Alignment(vertical="center", wrap_text=True)
ws.row_dimensions[1].height = 32

for r in R:
    ws.append(list(r))
    row = ws.max_row
    fill = PatternFill("solid", fgColor=BUS_FILL.get(r[0], "FFFFFF"))
    for c in range(1, len(H) + 1):
        cell = ws.cell(row=row, column=c)
        cell.border = BORDER
        cell.alignment = Alignment(vertical="top", wrap_text=True)
        cell.fill = fill
    ws.cell(row=row, column=1).font = Font(bold=True)
    ws.cell(row=row, column=2).font = Font(bold=True)

ws.freeze_panes = "C2"
ws.auto_filter.ref = f"A1:{get_column_letter(len(H))}{ws.max_row}"
for i, w in enumerate([18, 12, 9, 16, 9, 10, 30, 14, 20, 36, 22, 60, 28], start=1):
    ws.column_dimensions[get_column_letter(i)].width = w

ws.append([])
ws.append([])
start = ws.max_row + 1
for k, v in NOTES:
    ws.append([k, v])
    row = ws.max_row
    ws.cell(row=row, column=1).font = Font(bold=True)
    ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=len(H))
    ws.cell(row=row, column=2).alignment = Alignment(vertical="top", wrap_text=True)
    if v and len(v) > 150:
        ws.row_dimensions[row].height = 32
ws.cell(row=start, column=1).font = Font(bold=True, size=12)

wb.save(OUT)
print("rows:", len(R), "saved", OUT)
