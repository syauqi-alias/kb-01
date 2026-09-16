"""
Build KB-01_connections.xlsx from:
  - KiCad XML netlist (kicad-cli sch export netlist --format kicadxml)
  - KB-01.kicad_pcb (footprint layer/position, tracks, vias, zones)
  - KB-01.kicad_pro (net classes + pattern assignments)
  - DRC JSON (kicad-cli pcb drc) for per-net unrouted counts
  - ROUTING.md / README.md knowledge (routing tier, bus map) encoded below
"""
import fnmatch
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict, OrderedDict
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

NETLIST_XML, PCB_FILE, PRO_FILE, DRC_JSON, OUT_XLSX = sys.argv[1:6]

# --------------------------------------------------------------------------
# 1. Netlist XML
# --------------------------------------------------------------------------
root = ET.parse(NETLIST_XML).getroot()

sheets = OrderedDict()
for sh in root.find("design").findall("sheet"):
    tb = sh.find("title_block")
    sheets[sh.get("name")] = tb.findtext("source") if tb is not None else ""

components = OrderedDict()
for c in root.find("components").findall("comp"):
    ref = c.get("ref")
    props = {p.get("name"): p.get("value") for p in c.findall("property")}
    fields = {f.get("name"): (f.text or "") for f in c.find("fields").findall("field")} if c.find("fields") is not None else {}
    ls = c.find("libsource")
    sp = c.find("sheetpath")
    pins = []
    units = c.find("units")
    if units is not None:
        for u in units.findall("unit"):
            for p in u.find("pins").findall("pin"):
                pins.append(p.get("num"))
    components[ref] = dict(
        ref=ref,
        value=c.findtext("value") or "",
        footprint=c.findtext("footprint") or "",
        datasheet=c.findtext("datasheet") or "",
        description=c.findtext("description") or "",
        lib=ls.get("lib") if ls is not None else "",
        part=ls.get("part") if ls is not None else "",
        mouser=(props.get("mouser") or fields.get("mouser") or "").strip(),
        snapeda=(props.get("SNAPEDA_PN") or fields.get("SNAPEDA_PN") or "").strip(),
        sheet=sp.get("names") if sp is not None else "",
        sheetfile=props.get("Sheetfile", ""),
        pins_declared=pins,
        dnp="dnp" in props,
        excl_board="exclude_from_board" in props,
        excl_bom="exclude_from_bom" in props,
    )

nets = OrderedDict()
for n in root.find("nets").findall("net"):
    name = n.get("name")
    nodes = []
    for nd in n.findall("node"):
        nodes.append(dict(
            ref=nd.get("ref"),
            pin=nd.get("pin"),
            pinfunction=nd.get("pinfunction", "") or "",
            pintype=nd.get("pintype", "") or "",
        ))
    nets[name] = dict(code=int(n.get("code")), name=name, xml_class=n.get("class", ""), nodes=nodes)

# --------------------------------------------------------------------------
# 2. PCB S-expression parse
# --------------------------------------------------------------------------
def parse_sexp(text):
    tokens = re.finditer(r'"((?:[^"\\]|\\.)*)"|\(|\)|[^\s()"]+', text)
    stack = [[]]
    for m in tokens:
        t = m.group(0)
        if t == "(":
            stack.append([])
        elif t == ")":
            node = stack.pop()
            stack[-1].append(node)
        elif m.group(1) is not None:
            stack[-1].append(m.group(1))
        else:
            stack[-1].append(t)
    return stack[0][0]

pcb = parse_sexp(open(PCB_FILE, encoding="utf-8").read())

def kids(node, key):
    return [k for k in node if isinstance(k, list) and k and k[0] == key]

def kid(node, key):
    ks = kids(node, key)
    return ks[0] if ks else None

def netname_of(node):
    """KiCad 10 writes (net "name"); older files write (net <code> "name")."""
    netk = kid(node, "net")
    if not netk or len(netk) < 2:
        return ""
    last = netk[-1]
    if len(netk) == 2 and last.isdigit():
        return pcb_nets.get(int(last), "")
    return last

pcb_nets = {}          # code -> name
fp_by_ref = {}         # ref -> dict(layer, x, y, rot, pads{pin: (netname, layers)})
seg_by_net = defaultdict(list)   # net name -> list of (layer, width, length)
via_by_net = defaultdict(list)   # net name -> list of (layers, size, drill)
zone_by_net = defaultdict(list)  # net name -> list of layers
dp_gap = {}

for item in pcb:
    if not isinstance(item, list):
        continue
    tag = item[0]
    if tag == "net":
        if len(item) > 2:
            pcb_nets[int(item[1])] = item[2]
    elif tag == "footprint":
        layer = kid(item, "layer")[1]
        at = kid(item, "at")
        x, y = float(at[1]), float(at[2])
        rot = float(at[3]) if len(at) > 3 else 0.0
        ref = ""
        for p in kids(item, "property"):
            if p[1] == "Reference":
                ref = p[2]
        pads = {}
        for pd in kids(item, "pad"):
            nname = netname_of(pd)
            lay = kid(pd, "layers")
            pads[pd[1]] = (nname, " ".join(lay[1:]) if lay else "")
        fp_by_ref[ref] = dict(layer=layer, x=x, y=y, rot=rot, pads=pads, fpname=item[1])
    elif tag == "segment":
        s, e = kid(item, "start"), kid(item, "end")
        ln = math.hypot(float(e[1]) - float(s[1]), float(e[2]) - float(s[2]))
        w = float(kid(item, "width")[1])
        lay = kid(item, "layer")[1]
        nname = netname_of(item)
        seg_by_net[nname].append((lay, w, ln))
    elif tag == "arc":
        s, m, e = kid(item, "start"), kid(item, "mid"), kid(item, "end")
        ln = math.hypot(float(m[1]) - float(s[1]), float(m[2]) - float(s[2])) + \
             math.hypot(float(e[1]) - float(m[1]), float(e[2]) - float(m[2]))
        w = float(kid(item, "width")[1])
        lay = kid(item, "layer")[1]
        nname = netname_of(item)
        seg_by_net[nname].append((lay, w, ln))
    elif tag == "via":
        lay = kid(item, "layers")
        size = float(kid(item, "size")[1])
        drill = float(kid(item, "drill")[1])
        nname = netname_of(item)
        via_by_net[nname].append(("-".join(lay[1:]), size, drill))
    elif tag == "zone":
        nn = kid(item, "net_name")
        nname = nn[1] if nn else ""
        lay = kid(item, "layers") or kid(item, "layer")
        if lay:
            zone_by_net[nname].extend(lay[1:])

# --------------------------------------------------------------------------
# 3. Net classes (.kicad_pro)
# --------------------------------------------------------------------------
pro = json.load(open(PRO_FILE, encoding="utf-8"))
ns = pro.get("net_settings", {})
classes = OrderedDict((c["name"], c) for c in ns.get("classes", []))
patterns = ns.get("netclass_patterns", []) or []

def net_class_for(name):
    for p in patterns:
        if fnmatch.fnmatchcase(name, p["pattern"]):
            return p["netclass"]
    return "Default"

# --------------------------------------------------------------------------
# 4. DRC unconnected items -> per-net count and pair list
# --------------------------------------------------------------------------
drc = json.load(open(DRC_JSON, encoding="utf-8"))
unrouted_by_net = defaultdict(int)
unrouted_pairs = []
pat = re.compile(r"^(.*?) \[(.*)\] of (\S+?)(?: on (\S+))?$")
for u in drc.get("unconnected_items", []):
    its = u.get("items", [])
    parsed = []
    for it in its:
        m = pat.match(it["description"])
        if m:
            parsed.append(dict(what=m.group(1), net=m.group(2), ref=m.group(3), layer=m.group(4) or "PTH",
                               x=it["pos"]["x"], y=it["pos"]["y"]))
        else:
            d = it["description"]
            mn = re.search(r"\[(.*?)\]", d)
            ml = re.search(r" on (\S+)", d)
            parsed.append(dict(what=d.split(" [")[0], net=mn.group(1) if mn else "", ref="", layer=ml.group(1) if ml else "",
                               x=it["pos"]["x"], y=it["pos"]["y"]))
    netname = next((p["net"] for p in parsed if p["net"]), "")
    unrouted_by_net[netname] += 1
    unrouted_pairs.append((netname, parsed))

# --------------------------------------------------------------------------
# 5. Design knowledge: tiers, interfaces, net type
# --------------------------------------------------------------------------
GPIO_BUS = {  # from README bus map
    "GPIO2": ("I2C1", "SDA1"), "GPIO3": ("I2C1", "SCL1"),
    "GPIO4": ("I2C2", "SDA2"), "GPIO5": ("I2C2", "SCL2"),
    "GPIO8": ("SPI0", "CE0"), "GPIO9": ("SPI0", "MISO"), "GPIO10": ("SPI0", "MOSI"), "GPIO11": ("SPI0", "SCLK"),
    "GPIO14": ("UART0", "TXD"), "GPIO15": ("UART0", "RXD"),
    "GPIO7": ("PWM / buzzer", "PWM"),
}

LEFTOVER_RE = re.compile(r"^/CM5_(high_speed|GPIO)/(HDMI[01]_|USB3-[01]-|TRD[0-3]_|DPHY1_)")
POWER_NAMES = {"+3V3", "+3V_CHRG", "+5V", "VBUS", "/Battery_charger/Vsys", "/CM5_GPIO/+1.8v",
               "/GNSS/3.3V_GNSS", "/PCIe_NVMe/M.2_3v3", "/GNSS/VCC_RF", "/CM5_GPIO/SD_PWR",
               "Net-(U1-PMID)", "Net-(U1-REGN)", "Net-(U1-BTST)"}

def short(name):
    return name.rsplit("/", 1)[-1] if name.startswith("/") else name

def net_type(name, nodes):
    if name == "GND":
        return "Ground"
    if name.startswith("unconnected-"):
        return "Unconnected pin"
    if name in POWER_NAMES or any(n["pintype"] == "power_out" for n in nodes):
        return "Power"
    s = short(name)
    if re.search(r"(_P|_N|_p|_n|D\+|D-|\+|-)$", s) and not s.startswith("Net-("):
        return "Differential pair"
    if name.startswith("Net-("):
        return "Local (auto-named)"
    return "Signal"

def diff_partner(name):
    s = name
    for a, b in (("_P", "_N"), ("_N", "_P"), ("D+", "D-"), ("D-", "D+")):
        if s.endswith(a):
            return s[: -len(a)] + b
    return ""

def interface_for(name, nodes):
    s = short(name)
    if name in ("Net-(D5-A1)", "GNSS_RF", "Net-(U8-RFIN)", "/GNSS/RF_IN", "/GNSS/VCC_RF", "/GNSS/RF_EN"):
        return "GNSS RF"
    if s.startswith("PCIE_"):
        return "PCIe (NVMe)"
    if s.startswith("DPHY0_"):
        return "DSI0 (display)"
    if s.startswith("DPHY1_"):
        return "DSI1 (unused - leftover)"
    if s.startswith("HDMI0_"):
        return "HDMI0 (unused - leftover)"
    if s.startswith("HDMI1_"):
        return "HDMI1 (unused - leftover)"
    if s.startswith("USB3-0-"):
        return "USB3-0 (unused - leftover)"
    if s.startswith("USB3-1-"):
        return "USB3-1 (unused - leftover)"
    if s.startswith("TRD"):
        return "Ethernet (unused - leftover)"
    if s.startswith("SD_"):
        return "SD card (SDIO)"
    if s in ("USB_D+", "USB_D-", "MUX_D+", "MUX_D-", "CHG_D+", "CHG_D-", "SEL", "USBOTG", "CC1", "CC2") or name.startswith("Net-(J3-CC"):
        return "USB 2.0 / USB-C"
    if s in ("GNSS_SCL", "GNSS_SDA"):
        return "GNSS I2C (Teseo)"
    if s in ("ID_SC", "ID_SD", "SCL0", "SDA0", "EEPROM_nWP"):
        return "I2C0 (HAT ID EEPROM)"
    if s == "GNSS_PPS":
        return "GNSS PPS"
    if s in GPIO_BUS:
        return GPIO_BUS[s][0]
    if s.startswith("GPIO"):
        return "GPIO"
    if name == "Net-(J8-SUSCLK)":
        return "SUSCLK (32.768 kHz to M.2)"
    if name in ("Net-(U4-SW)", "Net-(U4-FB)", "Net-(U10-LX)", "Net-(FL1-INPUT)", "Net-(FL1-OUTPUT)", "/PCIe_NVMe/FB"):
        return "Switching regulator"
    if name in ("Net-(U1-ILIM)", "/Battery_charger/Fuel_G", "Net-(U7-VCC)", "Net-(U1-PMID)", "Net-(U1-REGN)", "Net-(U1-BTST)"):
        return "Charger / fuel gauge"
    if s in ("PWR_BUT", "nPWR_LED", "PMIC_ENABLE", "nRPIBOOT", "WL_nDis", "BT_nDis", "SYNC_OUT", "TACHO", "PWM", "CAM_GPIO0", "CAM_GPIO1", "ETH_LEDG", "ETH_LEDY", "VBUS_EN", "PCIE_PWR_EN", "SD_PWR_ON", "RESET"):
        return "CM5 control / status"
    t = net_type(name, nodes)
    if t in ("Power", "Ground"):
        return "Power rail"
    if t == "Local (auto-named)":
        sh = sorted({components[n["ref"]]["sheet"].strip("/") for n in nodes if n["ref"] in components})
        return "Local net (" + ", ".join(sh) + " sheet)"
    return ""

def tier_for(name, nodes):
    s = short(name)
    if name.startswith("unconnected-"):
        return "n/a (no connection)"
    if LEFTOVER_RE.match(name):
        return "Do not route - delete from schematic"
    if name == "GND":
        return "Tier 0 - GND planes In1/In4"
    if name in ("Net-(D5-A1)", "GNSS_RF"):
        return "Tier 1 - GNSS RF"
    if re.match(r"PCIE_(TX|RX|CLK)_", s):
        return "Tier 2 - PCIe"
    if s.startswith("DPHY0_"):
        return "Tier 3 - DSI0"
    if name in ("Net-(U4-SW)", "Net-(U10-LX)", "Net-(U1-BTST)", "Net-(U4-FB)", "/PCIe_NVMe/FB"):
        return "Tier 4 - Switcher hot loop"
    if re.match(r"(USB|MUX|CHG)_D[+-]$", s):
        return "Tier 5 - USB 2.0"
    if net_type(name, nodes) == "Power":
        return "Tier 6 - Power distribution"
    if s in GPIO_BUS and GPIO_BUS[s][0] in ("I2C1", "I2C2", "SPI0", "UART0"):
        return "Tier 7 - Bus (" + GPIO_BUS[s][0] + ")"
    if s.startswith("SD_") or name == "Net-(J8-SUSCLK)" or s in ("GNSS_SCL", "GNSS_SDA", "SCL0", "SDA0", "ID_SC", "ID_SD"):
        return "Tier 7 - Bus"
    return "Tier 8 - GPIO / UI / sense"

def layer_intent(name, nodes):
    t = tier_for(name, nodes)
    if t.startswith("Tier 0"):
        return "In1.Cu + In4.Cu solid pours"
    if t.startswith("Tier 1") or t.startswith("Tier 2") or t.startswith("Tier 3"):
        return "B.Cu only, no vias"
    if t.startswith("Tier 4"):
        return "Same layer as IC, short polygon"
    if t.startswith("Tier 5"):
        return "F.Cu (J3-U2-U1); MUX pair crosses to B.Cu"
    if t.startswith("Tier 6"):
        return "Outer polygons + In3.Cu pours"
    if t.startswith("Tier 7"):
        return "In2.Cu (one axis) or B.Cu"
    if t.startswith("Tier 8"):
        return "Any"
    return ""

def clean_pinfunc(fn, pin):
    if not fn:
        return ""
    suffix = "_" + pin
    if fn.endswith(suffix):
        fn = fn[: -len(suffix)]
    fn = re.sub(r"~\{([^}]*)\}", r"\1#", fn)  # KiCad overbar -> trailing '#'
    return fn

PASSIVE_PREFIX = ("R", "C", "L", "FB", "TP", "D", "FL")

def on_board_label(comp):
    if not comp:
        return ""
    if comp.get("excl_board") and comp.get("dnp"):
        return "No (DNP, excluded)"
    if comp.get("excl_board"):
        return "No (excluded from board)"
    if comp.get("dnp"):
        return "Footprint only (DNP)"
    return "Yes"

def is_passive_ref(ref):
    m = re.match(r"([A-Za-z]+)", ref)
    pre = m.group(1) if m else ""
    return pre in PASSIVE_PREFIX

# --------------------------------------------------------------------------
# 6. Derived per-net data
# --------------------------------------------------------------------------
net_rows = OrderedDict()
for name, nd in nets.items():
    nodes = nd["nodes"]
    refs = sorted({n["ref"] for n in nodes}, key=lambda r: (re.sub(r"\d+", "", r), int(re.search(r"\d+", r).group()) if re.search(r"\d+", r) else 0))
    active = [r for r in refs if not is_passive_ref(r)]
    passive = [r for r in refs if is_passive_ref(r)]
    sheet_set = sorted({components[n["ref"]]["sheet"] for n in nodes if n["ref"] in components})
    segs = seg_by_net.get(name, [])
    vias = via_by_net.get(name, [])
    zones = zone_by_net.get(name, [])
    seg_layers = sorted({s[0] for s in segs})
    widths = sorted({s[1] for s in segs})
    total_len = sum(s[2] for s in segs)
    unrouted = unrouted_by_net.get(name, 0)
    copper = bool(segs or vias or zones)
    on_board = [n for n in nodes if not components.get(n["ref"], {}).get("excl_board")]
    if name.startswith("unconnected-") or len(on_board) < 2:
        status = "n/a (fewer than 2 pins on board)"
    elif unrouted == 0 and copper:
        status = "Routed"
    elif unrouted == 0 and not copper:
        status = "Routed (pads touch / no copper needed)"
    elif copper:
        status = "Partial"
    else:
        status = "Not started"
    cls = net_class_for(name)
    cdef = classes.get(cls, {})
    net_rows[name] = dict(
        name=name, short=short(name), code=nd["code"],
        type=net_type(name, nodes),
        interface=interface_for(name, nodes),
        tier=tier_for(name, nodes),
        layer_intent=layer_intent(name, nodes),
        net_class=cls,
        track_w=cdef.get("track_width", ""),
        dp_w=cdef.get("diff_pair_width", "") if cls.startswith("DP_") else "",
        dp_gap=cdef.get("diff_pair_gap", "") if cls.startswith("DP_") else "",
        clearance=cdef.get("clearance", ""),
        partner=diff_partner(name) if net_type(name, nodes) == "Differential pair" else "",
        sheets=", ".join(sheet_set),
        pin_count=len(nodes),
        pins_on_board=len(on_board),
        comp_count=len(refs),
        active=", ".join(active),
        passive=", ".join(passive),
        members="; ".join(f"{n['ref']}.{n['pin']}" + (f" ({clean_pinfunc(n['pinfunction'], n['pin'])})" if n["pinfunction"] else "") for n in nodes),
        seg_count=len(segs),
        total_len=round(total_len, 2),
        seg_layers=", ".join(seg_layers),
        widths=", ".join(f"{w:g}" for w in widths),
        via_count=len(vias),
        zones=", ".join(sorted(set(zones))),
        unrouted=unrouted,
        status=status,
        leftover="Yes" if LEFTOVER_RE.match(name) else "",
    )

# --------------------------------------------------------------------------
# 7. Workbook
# --------------------------------------------------------------------------
wb = Workbook()
HDR_FILL = PatternFill("solid", fgColor="1F4E78")
HDR_FONT = Font(bold=True, color="FFFFFF")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
TYPE_FILL = {
    "Ground": "D9D9D9",
    "Power": "FCE4D6",
    "Differential pair": "DDEBF7",
    "Signal": "FFFFFF",
    "Local (auto-named)": "F2F2F2",
    "Unconnected pin": "FFF2CC",
}
STATUS_FILL = {"Routed": "E2EFDA", "Partial": "FFF2CC", "Not started": "F8CBAD",
               "Do not route": "E4DFEC"}

def write_sheet(ws, headers, rows, widths=None, wrap_cols=(), fill_col=None, fill_map=None, status_col=None):
    ws.append(headers)
    for c in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill = HDR_FILL
        cell.font = HDR_FONT
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        cell.border = BORDER
    for r in rows:
        ws.append(r)
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, max_col=len(headers)):
        for cell in row:
            cell.border = BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=(cell.column in wrap_cols))
        if fill_col is not None and fill_map:
            key = row[fill_col - 1].value
            col = fill_map.get(key)
            if col:
                row[fill_col - 1].fill = PatternFill("solid", fgColor=col)
        if status_col is not None:
            v = str(row[status_col - 1].value or "")
            for k, col in STATUS_FILL.items():
                if v.startswith(k):
                    row[status_col - 1].fill = PatternFill("solid", fgColor=col)
    if widths:
        for i, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    ws.row_dimensions[1].height = 32

# ---- README sheet
ws = wb.active
ws.title = "README"
readme = [
    ["KB-01 (Komputer Basikal) - connection workbook"],
    [""],
    ["Generated", datetime.now().strftime("%Y-%m-%d %H:%M")],
    ["Schematic source", root.find("design").findtext("source")],
    ["Netlist tool", root.find("design").findtext("tool")],
    ["PCB file", PCB_FILE],
    ["DRC run", f"{drc.get('kicad_version','')} on {drc.get('date','')}"],
    ["Schematic/PCB parity", "OK - 0 parity issues" if not drc.get("schematic_parity") else f"{len(drc['schematic_parity'])} parity issues"],
    ["Components", len(components)],
    ["Nets", len(nets)],
    ["Pin connections (nodes)", sum(len(n['nodes']) for n in nets.values())],
    ["Unrouted connections (DRC)", len(drc.get("unconnected_items", []))],
    [""],
    ["Sheet", "What it contains"],
    ["Connections", "One row per pin-to-net connection (the full netlist, flattened). Filter by Net, Ref, Sheet, Interface or Tier."],
    ["Nets", "One row per net: type, interface, routing tier, net class, members, and routing status from the PCB + DRC."],
    ["CM5 Pinout", "Every CM5 (Module1) pin: its net and what else sits on that net. Use this to check GPIO / bus assignments against the spreadsheet."],
    ["Components", "One row per reference designator: value, footprint, part numbers, sheet, PCB layer and position."],
    ["Unrouted (DRC)", "Every missing connection reported by DRC, as pad-to-pad pairs. Shrinks to zero as routing completes."],
    ["Unconnected pins", "Pins with no net (KiCad 'unconnected-' nets). Includes the M.2 lanes 1-3 that are intentionally unused."],
    ["Leftover nets", "Nets carried over from the CM5 IO board with no destination on KB-01 (HDMI, USB3, Ethernet, DSI1). ROUTING.md says delete them before Tier 0."],
    ["Net Classes", "Track / diff-pair / via geometry per net class from KB-01.kicad_pro, plus the pattern rules that assign them."],
    [""],
    ["Column notes", ""],
    ["Net type", "Ground / Power / Differential pair / Signal / Local (auto-named Net-(...)) / Unconnected pin. Power = named rail or a pin of type power_out on the net."],
    ["Interface", "Bus or function per README.md bus map (I2C1 = GPIO2/3, I2C2 = GPIO4/5, SPI0 = GPIO8-11, UART0 = GPIO14/15). Blank if not obvious from the net name."],
    ["Routing tier", "From ROUTING.md tiers 0-8. 'Do not route' = leftover CM5 IO board nets."],
    ["Layer intent", "Where ROUTING.md / README stackup says this net should live."],
    ["Net class", "Resolved from the netclass_patterns in KB-01.kicad_pro (same rules KiCad uses). Everything else is Default."],
    ["Routing status", "Routed = DRC reports 0 missing connections and copper exists. Partial = some copper, still missing connections. Not started = no copper on the net yet. n/a = fewer than 2 on-board pins, nothing to route."],
    ["On board?", "From the schematic symbol flags. 'No (DNP, excluded)' parts have no footprint on the PCB (e.g. the spare Teseo-LIV3F + MAX2659 GNSS front-end, RTC battery, test points). Their pins still appear in the netlist."],
    ["Track length", "Sum of track + arc lengths on the net in mm (from the .kicad_pcb). Not a timing-accurate length; for diff-pair matching use KiCad's length tuner."],
    ["Pin function", "KiCad pin name with the trailing '_<pin>' suffix removed. Active-low overbar shown as a trailing '#'."],
    ["Pin type", "KiCad electrical type: input, output, bidirectional, power_in, power_out, passive, open_collector, etc."],
    ["X / Y (mm)", "Footprint origin in KiCad board coordinates (top-left origin, Y grows downward)."],
]
for r in readme:
    ws.append(r)
ws["A1"].font = Font(bold=True, size=14)
for r in (14, 24):
    ws.cell(row=r, column=1).font = Font(bold=True)
    ws.cell(row=r, column=2).font = Font(bold=True)
ws.column_dimensions["A"].width = 30
ws.column_dimensions["B"].width = 120
for row in ws.iter_rows(min_row=1, max_row=ws.max_row, max_col=2):
    for cell in row:
        cell.alignment = Alignment(vertical="top", wrap_text=True)

# ---- Connections sheet (pin level)
ws = wb.create_sheet("Connections")
headers = ["Net", "Net (short)", "Net type", "Interface", "Routing tier", "Net class",
           "Ref", "Pin", "Pin function", "Pin type", "Component value", "Component description",
           "Sheet", "On board?", "PCB layer", "X (mm)", "Y (mm)",
           "Other components on net", "Pins on net", "Routing status", "Unrouted (DRC)"]
rows = []
for name, nr in net_rows.items():
    nd = nets[name]
    for n in sorted(nd["nodes"], key=lambda n: (is_passive_ref(n["ref"]), n["ref"], n["pin"])):
        comp = components.get(n["ref"], {})
        fp = fp_by_ref.get(n["ref"], {})
        others = [f"{m['ref']}.{m['pin']}" for m in nd["nodes"] if not (m["ref"] == n["ref"] and m["pin"] == n["pin"])]
        rows.append([
            name, nr["short"], nr["type"], nr["interface"], nr["tier"], nr["net_class"],
            n["ref"], n["pin"], clean_pinfunc(n["pinfunction"], n["pin"]), n["pintype"],
            comp.get("value", ""), comp.get("description", ""),
            comp.get("sheet", ""), on_board_label(comp), fp.get("layer", ""), fp.get("x", ""), fp.get("y", ""),
            ", ".join(others), nr["pin_count"], nr["status"], nr["unrouted"],
        ])
write_sheet(ws, headers, rows,
            widths=[30, 18, 16, 20, 30, 14, 10, 7, 22, 13, 18, 40, 20, 14, 9, 9, 9, 50, 8, 16, 10],
            wrap_cols=(12, 18), fill_col=3, fill_map=TYPE_FILL, status_col=20)

# ---- Nets sheet
ws = wb.create_sheet("Nets")
headers = ["Net", "Net (short)", "Net type", "Interface", "Diff-pair partner", "Routing tier", "Layer intent",
           "Net class", "Track width (mm)", "DP width (mm)", "DP gap (mm)", "Clearance (mm)",
           "Sheets", "Pins", "Pins on board", "Components", "ICs / connectors / switches", "Passives",
           "Routing status", "Unrouted (DRC)", "Track segments", "Track length (mm)", "Track layers", "Track widths used (mm)", "Vias", "Zones (layers)",
           "Leftover?", "All pins (ref.pin (function))"]
rows = []
for name, nr in net_rows.items():
    rows.append([nr["name"], nr["short"], nr["type"], nr["interface"], nr["partner"], nr["tier"], nr["layer_intent"],
                 nr["net_class"], nr["track_w"], nr["dp_w"], nr["dp_gap"], nr["clearance"],
                 nr["sheets"], nr["pin_count"], nr["pins_on_board"], nr["comp_count"], nr["active"], nr["passive"],
                 nr["status"], nr["unrouted"], nr["seg_count"], nr["total_len"], nr["seg_layers"], nr["widths"], nr["via_count"], nr["zones"],
                 nr["leftover"], nr["members"]])
write_sheet(ws, headers, rows,
            widths=[30, 18, 16, 22, 28, 32, 30, 14, 9, 9, 9, 9, 28, 6, 7, 8, 30, 30, 16, 9, 8, 10, 16, 14, 6, 18, 8, 80],
            wrap_cols=(13, 17, 18, 28), fill_col=3, fill_map=TYPE_FILL, status_col=19)

# ---- CM5 Pinout sheet
ws = wb.create_sheet("CM5 Pinout")
headers = ["CM5 pin", "CM5 pin function", "Pin type", "Net", "Net type", "Interface", "Bus role (README)", "Routing tier",
           "Connected to (ref.pin function)", "Routing status", "Unrouted (DRC)", "Notes"]
cm5_ref = next((r for r in components if r.lower().startswith("module")), None)
rows = []
if cm5_ref:
    cm5_nodes = []
    for name, nd in nets.items():
        for n in nd["nodes"]:
            if n["ref"] == cm5_ref:
                cm5_nodes.append((n, name))
    def pinkey(t):
        p = t[0]["pin"]
        return (0, int(p)) if p.isdigit() else (1, p)
    for n, name in sorted(cm5_nodes, key=pinkey):
        nr = net_rows[name]
        nd = nets[name]
        others = [f"{m['ref']}.{m['pin']} {clean_pinfunc(m['pinfunction'], m['pin'])}".strip() for m in nd["nodes"] if m["ref"] != cm5_ref]
        s = nr["short"]
        role = GPIO_BUS.get(s, ("", ""))[1]
        note = ""
        if name.startswith("unconnected-"):
            note = "No connection"
        elif nr["leftover"]:
            note = "Leftover from CM5 IO board - delete"
        elif s == "GPIO0":
            note = "Spare (HAT EEPROM ID_SD)"
        rows.append([n["pin"], clean_pinfunc(n["pinfunction"], n["pin"]), n["pintype"], name, nr["type"], nr["interface"], role, nr["tier"],
                     "; ".join(others), nr["status"], nr["unrouted"], note])
write_sheet(ws, headers, rows,
            widths=[8, 26, 13, 30, 16, 22, 12, 30, 70, 16, 9, 30],
            wrap_cols=(9,), fill_col=5, fill_map=TYPE_FILL, status_col=10)

# ---- Components sheet
ws = wb.create_sheet("Components")
headers = ["Ref", "Value", "Part (lib:symbol)", "Description", "Footprint", "Mouser PN", "SnapEDA PN", "Datasheet",
           "Sheet", "Sheet file", "On board?", "DNP", "Excluded from board", "Excluded from BOM", "PCB layer", "X (mm)", "Y (mm)", "Rotation", "Pins (declared)", "Pins connected", "Pins unconnected", "Nets (short names)"]
rows = []
node_by_ref = defaultdict(list)
for name, nd in nets.items():
    for n in nd["nodes"]:
        node_by_ref[n["ref"]].append((n, name))
def refkey(r):
    m = re.match(r"([A-Za-z]+)(\d*)", r)
    return (m.group(1), int(m.group(2) or 0))
for ref in sorted(components, key=refkey):
    c = components[ref]
    fp = fp_by_ref.get(ref, {})
    nodes_here = node_by_ref.get(ref, [])
    connected = [n for n, nm in nodes_here if not nm.startswith("unconnected-")]
    unconn = [n for n, nm in nodes_here if nm.startswith("unconnected-")]
    netnames = sorted({net_rows[nm]["short"] for n, nm in nodes_here if not nm.startswith("unconnected-")})
    rows.append([ref, c["value"], f"{c['lib']}:{c['part']}", c["description"], c["footprint"], c["mouser"], c["snapeda"], c["datasheet"],
                 c["sheet"], c["sheetfile"], on_board_label(c), "Yes" if c["dnp"] else "", "Yes" if c["excl_board"] else "", "Yes" if c["excl_bom"] else "",
                 fp.get("layer", ""), fp.get("x", ""), fp.get("y", ""), fp.get("rot", ""),
                 len(c["pins_declared"]), len(connected), len(unconn), ", ".join(netnames)])
write_sheet(ws, headers, rows,
            widths=[9, 20, 34, 50, 50, 22, 14, 30, 20, 22, 18, 6, 10, 10, 9, 9, 9, 8, 8, 8, 8, 60],
            wrap_cols=(4, 5, 22))

# ---- Unrouted (DRC) sheet
ws = wb.create_sheet("Unrouted (DRC)")
headers = ["Net", "Interface", "Routing tier", "Net class",
           "Item A", "Ref A", "Layer A", "X A", "Y A", "Item B", "Ref B", "Layer B", "X B", "Y B", "Straight-line distance (mm)"]
rows = []
for netname, parsed in sorted(unrouted_pairs, key=lambda t: (net_rows.get(t[0], {}).get("tier", ""), t[0])):
    nr = net_rows.get(netname, {})
    a = parsed[0] if parsed else {}
    b = parsed[1] if len(parsed) > 1 else {}
    dist = round(math.hypot(a.get("x", 0) - b.get("x", 0), a.get("y", 0) - b.get("y", 0)), 2) if a and b else ""
    rows.append([netname, nr.get("interface", ""), nr.get("tier", ""), nr.get("net_class", ""),
                 a.get("what", ""), a.get("ref", ""), a.get("layer", ""), a.get("x", ""), a.get("y", ""),
                 b.get("what", ""), b.get("ref", ""), b.get("layer", ""), b.get("x", ""), b.get("y", ""), dist])
write_sheet(ws, headers, rows, widths=[30, 22, 32, 14, 16, 9, 8, 9, 9, 16, 9, 8, 9, 9, 12])

# ---- Unconnected pins sheet
ws = wb.create_sheet("Unconnected pins")
headers = ["Ref", "Pin", "Pin function", "Pin type", "Component value", "Sheet", "KiCad net name", "Notes"]
rows = []
for name, nd in nets.items():
    if not name.startswith("unconnected-"):
        continue
    for n in nd["nodes"]:
        c = components.get(n["ref"], {})
        note = ""
        if n["ref"] == "J8" and re.match(r"PE[TR][pn][123]", n["pinfunction"] or ""):
            note = "Intentional - only PCIe lane 0 is wired"
        elif n["ref"] == "J8" and (n["pinfunction"] or "").startswith("NC"):
            note = "NC on M.2 M-key"
        elif n["ref"] == "J13":
            note = "J13 is a leftover connector - remove"
        rows.append([n["ref"], n["pin"], clean_pinfunc(n["pinfunction"], n["pin"]), n["pintype"], c.get("value", ""), c.get("sheet", ""), name, note])
rows.sort(key=lambda r: (refkey(r[0]), r[1]))
write_sheet(ws, headers, rows, widths=[9, 7, 22, 13, 22, 20, 40, 40])

# ---- Leftover nets sheet
ws = wb.create_sheet("Leftover nets")
headers = ["Net", "Interface", "Pins", "Components", "All pins (ref.pin (function))", "Action (ROUTING.md)"]
rows = []
for name, nr in net_rows.items():
    if nr["leftover"]:
        rows.append([name, nr["interface"], nr["pin_count"], nr["active"] + (", " + nr["passive"] if nr["passive"] else ""), nr["members"],
                     "Delete from CM5_high_speed.kicad_sch / CM5_GPIO.kicad_sch before Tier 0; remove J13"])
write_sheet(ws, headers, rows, widths=[34, 28, 6, 30, 60, 60], wrap_cols=(5,))

# ---- Net Classes sheet
ws = wb.create_sheet("Net Classes")
headers = ["Net class", "Clearance (mm)", "Track width (mm)", "Diff-pair width (mm)", "Diff-pair gap (mm)", "Via diameter (mm)", "Via drill (mm)",
           "Nets using it (resolved)", "Intended layer / reference (README)"]
intent = {
    "SE_50_Outer": "F.Cu or B.Cu, 50 ohm single-ended, ref adjacent GND plane",
    "DP_90_Outer": "F.Cu or B.Cu, 90 ohm diff (PCIe, USB 2.0)",
    "DP_100_Outer": "F.Cu or B.Cu, 100 ohm diff (DSI0)",
    "SE_50_Inner_Near": "In2 (ref In1) - not used by current rules",
    "SE_50_Inner_Far": "Inner far from plane - not used by current rules",
    "DP_90_Inner_Near": "Inner - not used by current rules",
    "DP_90_Inner_Far": "Inner - not used by current rules",
    "DP_100_Inner_Near": "Inner - not used by current rules",
    "DP_100_Inner_Far": "Inner - not used by current rules",
    "Default": "Everything else",
}
rows = []
for cname, c in classes.items():
    users = sum(1 for nr in net_rows.values() if nr["net_class"] == cname)
    rows.append([cname, c.get("clearance"), c.get("track_width"), c.get("diff_pair_width"), c.get("diff_pair_gap"),
                 c.get("via_diameter"), c.get("via_drill"), users, intent.get(cname, "")])
write_sheet(ws, headers, rows, widths=[20, 10, 10, 12, 12, 10, 10, 10, 50])
ws.append([])
ws.append(["Pattern rules (KB-01.kicad_pro -> net_settings.netclass_patterns)"])
ws.cell(row=ws.max_row, column=1).font = Font(bold=True)
ws.append(["Pattern", "Net class"])
for p in patterns:
    ws.append([p["pattern"], p["netclass"]])

wb.save(OUT_XLSX)

# diagnostics
print("components", len(components), "nets", len(nets), "nodes", sum(len(n["nodes"]) for n in nets.values()))
print("footprints in pcb", len(fp_by_ref), "missing fp for refs:", [r for r in components if r not in fp_by_ref])
from collections import Counter
print("net types", Counter(nr["type"] for nr in net_rows.values()))
print("tiers", Counter(nr["tier"] for nr in net_rows.values()))
print("status", Counter(nr["status"] for nr in net_rows.values()))
print("classes", Counter(nr["net_class"] for nr in net_rows.values()))
print("interfaces blank:", [n for n, nr in net_rows.items() if not nr["interface"] and nr["type"] not in ("Unconnected pin",)])
print("saved", OUT_XLSX)
