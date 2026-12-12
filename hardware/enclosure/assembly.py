# SPDX-License-Identifier: CERN-OHL-S-2.0
"""Assembly check for the remote case: placeholder internal parts plus every fit check.

Builds the case from parts/remote_box.py, adds placeholder models of the parts inside it (board,
switches, LEDs, USB-C, ESP32, nRF24, battery, A/B slider, ...), runs the fit checks, and shows the
result in OCP CAD Viewer. Exits non-zero if any check fails.

  python assembly.py                     checks + exploded view (top lifted 20 mm)
  python assembly.py --explode 0 --top-alpha 0.2      assembled, see-through top
  python assembly.py --finish            assembled, in the chosen finish colours
  python assembly.py --no-show           checks only
  python assembly.py --nrf-socket-h 8.5  with a standard nRF24 socket instead of the SLW
  python assembly.py --sweep CORNER_R 8 10 12 14      rebuild and check at each value
  python assembly.py --board out/hd_remote_board.step  real board (KiCad STEP) in place of the
                                         placeholders it covers, plus a clash check of every part

Export the board STEP with (from this folder):
  kicad-cli pcb export step --force --user-origin 100x80mm --subst-models
            -o out/hd_remote_board.step ../hd_remote/hd_remote.kicad_pcb
The user origin (100, 80) mm makes KiCad's coordinates match the case model's (X = x - 100,
Y = 80 - y); the board's underside is at z = 0 in the STEP.

The internal parts are placeholders for clearance checking, not a board layout. Their positions
follow the layout explored on 2026-11-13 (see README.md) and should be replaced by the board's
STEP export once the PCB is laid out.
"""
import argparse
import math
import re
import sys
from itertools import combinations
from pathlib import Path

from build123d import *
import ocp_vscode

MODEL = Path(__file__).parent / "parts" / "remote_box.py"

# ---- placeholder board layout (mm from the front end unless noted) ----
ESP_FRONT, ESP_L, ESP_W, ESP_H, ESP_ANT = 89.0, 25.5, 18.0, 3.1, 6.0   # WROOM-32E, antenna at -Y edge
NRF_HDR_D = 134.0                      # J401 header centre, mm from the front (fixed by the board)
NRF_SOCKET_H = 4.57                    # Samtec SLW-104-01-G-D (decided 2026-11-16, John); standard: 8.5
# Module measured 2026-11-16 (John, hiBCTR module): board 0.8, board + header spacer 3.8,
# board + crystal can 4.3 (the tallest part, HC-49S, ~11 x 4.65 mm footprint).
NRF_SPACER_H, NRF_PCB_T, NRF_PARTS_H = 3.0, 0.8, 1.2
# Measured 2026-11-16 (John): 28.8 x 14.9, header centre ~2.5 from the back edge, crystal 9.7 long
# starting ~7 from the back edge (centre 11.85).
NRF_XTAL_H, NRF_XTAL_L, NRF_XTAL_W, NRF_XTAL_FROM_END, NRF_XTAL_Y = 3.5, 9.7, 4.65, 11.85, 4.5
NRF_L, NRF_W, NRF_HDR_FROM_END = 28.8, 14.9, 2.5
NRF_BACK = NRF_HDR_D + NRF_HDR_FROM_END   # module's back end; antenna end points forward
PCB_GAP = 0.3                          # board edge to the inside of the walls
# Margin checks (candidate E, decided 2026-11-21, John, with keeping the case size): the test print
# came out the same size or larger, so the 0.3 mm gap leaves >= ~0.25 mm worst case (README, Test piece).
MIN_PCB_GAP = 0.3                      # board edge to the walls, measured on the model
MIN_PART_CLEAR = 0.5                   # every real board part to the case, caps, slider, battery, pipe
# Board parts allowed closer than MIN_PART_CLEAR: (STEP label prefix, object or None for all, minimum, why)
CLEAR_EXCEPTIONS = [
    ("hd_remote_PCB", None, 0.0, "the board itself: sits on the standoffs; edge gap checked on its own"),
    ("LED_D5_0mm_Horizontal", "shells", 0.0, "IR LEDs: fitted in their front-wall holes"),
    ("SW_PUSH_6mm_H13mm", "keycaps", 0.0, "key plungers under the caps: play checked on its own"),
    ("SW_SPDT_PCM12", "A/B slider", 0.0, "A/B actuator in the slider's notch: checked on its own"),
    ("ESP32-WROOM-32E", "shells", 0.2, "module edge on the board edge: takes the board-to-wall gap"),
    ("JST_PH_S2B-PH-K", "shells", 0.2, "battery connector at the board's back edge: board-to-wall gap"),
]
POST_NOTCH_CLEAR = 1.0                 # board notch radius beyond the post radius
PCB_HOLE_D, HEAD_D, HEAD_H, SCREW_L = 2.2, 3.2, 1.3, 6.0   # M2 board screws (head 3.2 x 1.3 measured, John)
SW_PIN_X, SW_PIN_Y = 3.25, 2.25        # 6 mm tactile switch pins at (+-6.5/2, +-4.5/2)
MIN_WEB = 2.0                          # thinnest key-face material allowed between openings
MIN_USB_ROUTING = 3.0                  # USB signal pads to the nearest nRF socket pin pad
# USB-C HRO TYPE-C-31-M-12 footprint (KiCad 10): mating face at fy = +3.65
USB_FACE_FY = 3.65
USB_SMD = [(-3.25, .6), (-2.45, .6), (-1.75, .3), (-1.25, .3), (-0.75, .3), (-0.25, .3),
           (0.25, .3), (0.75, .3), (1.25, .3), (1.75, .3), (2.45, .6), (3.25, .6)]
USB_SH = [(-4.32, -3.13, 2.1), (4.32, -3.13, 2.1), (-4.32, 1.05, 1.6), (4.32, 1.05, 1.6)]
# IR LED footprint LED_D5.0mm_Horizontal_O1.27mm_Z3.0mm: pads at fy 0, dome tip at fy 9.87
# Battery connector: JST PH S2B-PH-K side entry (footprint 5.9 x 7.6 mm; 6.0 mm tall per JST's PH
# catalogue p.3) on top of the board, mouth facing the front. The mating plug's envelope is a guess.
JST_MOUTH_D, JST_Y = 140.0, -9.15          # mouth position (mm from the front), centre y
JST_W, JST_DEPTH, JST_H = 5.9, 7.6, 4.8    # H measured on a loose S2B-PH-K (John, 2026-11-26; its width 5.5)
PLUG_L, PLUG_H = 3.0, 4.5                  # plug housing in front of the mouth (L: about 2.2 in John's
                                           # photo of a mated pair, 2026-11-26, plus margin; was 6.0)
# Battery leads go from the plug, across to a notch in the -Y (right-hand) board edge, down through
# it and under the board to the cell's back end. Keep-out bundle 2 mm wide x 2 mm tall.
NOTCH_FROM, NOTCH_TO, NOTCH_DEPTH = 128.0, 133.0, 3.0   # board-edge notch, mm from the front
LEAD_W, LEAD_H = 2.0, 2.0

# Where each real-part dimension comes from (2026-11-16). A passing check is only as good as its
# inputs: "guess" values print a warning so a pass on guesses isn't read as verified. Firm them up
# by measuring (on-hand parts) or from a datasheet, then relabel. Model constants live in
# remote_box.py; "test print" ones are set from the MJF test piece.
INPUT_SOURCES = {
    # nRF24 module (hiBCTR) and socket
    "NRF_SPACER_H": ("measured", "John 2026-11-16"), "NRF_PCB_T": ("measured", "John 2026-11-16"),
    "NRF_XTAL_H": ("measured", "John 2026-11-16"), "NRF_SOCKET_H": ("datasheet", "Samtec SLW"),
    "NRF_L": ("measured", "John 2026-11-16"), "NRF_W": ("measured", "John 2026-11-16"),
    "NRF_HDR_FROM_END": ("measured", "John 2026-11-16, ~2.5"),
    "NRF_XTAL_L": ("measured", "John 2026-11-16; width 4.65 still typical"),
    "NRF_XTAL_FROM_END": ("measured", "John 2026-11-16, ~7 to its end; side (Y) from a photo"),
    "NRF_PARTS_H": ("guess", "chip-area parts; the crystal is taller and measured"),
    # other parts
    "ESP_L": ("datasheet", "WROOM-32E 18 x 25.5 x 3.1"), "ESP_ANT": ("guess", "antenna zone length"),
    "HEAD_D": ("measured", "John 2026-11-21: HanTof M2 pan head 3.2 mm"),
    "HEAD_H": ("measured", "John 2026-11-21: HanTof M2 pan head 1.3 mm"),
    "SW_PIN_X": ("datasheet", "Same Sky TS02, 6.5 x 4.5 pitch"),
    "JST_H": ("measured", "John 2026-11-26: 4.8 tall, 5.5 wide (loose part); the catalogue's 6.0 was high"),
    "PLUG_L": ("photo estimate", "about 2.2 out of the mouth, from John's side photo 2026-11-26 scaled by "
               "J102's 4.8 mm height; 3.0 used. Height 4.5 kept (the photo suggests about 4)"),
    "SW_H": ("datasheet", "TS02-66-130, 13.0 mm"), "IND_LED_H": ("datasheet", "Kingbright WP59EGW"),
    "PIPE_L": ("datasheet", "Bivar PLP2-250"), "USB_W": ("datasheet", "HRO TYPE-C-31-M-12 shell"),
    "BATT_W": ("datasheet", "cell drawing 30 x 35 x 5; one cell measured 35.5 x 29.4 x 5.0 (John 2026-11-26)"),
    "AB_SW_BODY": ("measured", "board 1: can about 1.7 above the board (John 2026-11-26); 2.8 x 6.7 datasheet"), "AB_SW_ACT": ("datasheet", "sticks out 1.5 (top-down photo of board 1 about 1.6, 2026-12-11; KiCad model "
                                   "1.43); about 1.0 thick (John 2026-11-26)"),
    "AB_LEAD_L": ("photo estimate", "SW509's leads about 1.05 beyond the body (top-down photo, 2026-12-11; model 0.77)"),
    "AB_LEAD_H": ("photo estimate", "leads flat on the board, 'very low, like the CAD' (John 2026-12-11); "
                                    "model's leads 0.16 thick; 0.4 allows for solder"),
    "PIN_PROTRUDE": ("guess", "THT pin tips below the board (design allowance)"),
    # test print, reported by John 2026-11-21 (README, Test piece)
    "SO_HOLE_D": ("measured", "test print: M2 x 6 held well in the key fixture's 1.8 mm posts"),
    "LED_HOLE_D": ("measured", "test print: 5.2 best of 5.2/5.4/5.6"),
    "CAP_PLAY": ("measured", "test print: 0.3 worked well"),
    "PILOT_D": ("measured", "test piece: 1.8 bit well; 2.0 too easy, 1.6 slipped (2026-11-22)"),
    "CAP_CLEAR": ("measured", "test print: the .3 cap moved freely and wasn't loose side to side"),
    "PIPE_HOLE_D": ("datasheet", "Bivar PLP2: 2.92; ream or a touch of glue on the first case (John 2026-11-21)"),
}


def input_warnings():
    """Lines listing the inputs that are still guesses or wait for the test print."""
    out = []
    for kind in ("guess", "test print"):
        items = [f"{k} ({n})" if n else k for k, (s, n) in INPUT_SOURCES.items() if s == kind]
        if items:
            out.append(f"WARNING: {len(items)} input(s) are '{kind}':\n  " + "\n  ".join(items))
    return out

# Finish (decided 2026-11-21, John): dyed-black shells, natural grey keys and slider, legends unfilled
FINISH = {"shell": "#262626", "key": "#8a8a88", "legend": None, "indicator": "#d8e8d0",
          "ir": "#9fb4d8", "metal": "#c0c0c0"}


def load_model(overrides=None):
    """Run remote_box.py, optionally replacing top-level constants (NAME = value)."""
    src = MODEL.read_text(encoding="utf-8-sig")
    for name, value in (overrides or {}).items():
        src, n = re.subn(rf"^{name} = [^#\n]+", f"{name} = {value} ", src, count=1, flags=re.M)
        if n != 1:
            raise SystemExit(f"constant {name} not found in {MODEL.name}")
    ns = {"__name__": "remote_box", "__file__": str(MODEL)}
    exec(compile(src, str(MODEL), "exec"), ns)
    return ns


def ov(a, b):
    x = a & b
    return 0.0 if x is None else x.volume


def build_parts(m):
    """Placeholder internal parts, positioned from the model's constants."""
    L, W, WALL, Z0 = m["L"], m["W"], m["WALL"], m["Z0"]
    fx = lambda d: L / 2 - d
    top = Z0 + m["PCB_TOP_Z"]
    bot = Z0 + m["PCB_BOT_Z"]
    p = {}

    # board: outline follows the inner wall; notches round the case posts; holes for the standoffs
    so_pts = [(sx * m["SO_X"], sy * m["SO_Y"]) for sx in (-1, 1) for sy in (-1, 1)]
    with BuildPart() as pcb:
        with BuildSketch(Plane.XY.offset(bot)):
            RectangleRounded(L - 2 * (WALL + PCB_GAP), W - 2 * (WALL + PCB_GAP),
                             max(m["CORNER_R"] - WALL - PCB_GAP, 0.5))
            with Locations(*m["POSTS"]):
                Circle(m["BOSS_D"] / 2 + POST_NOTCH_CLEAR, mode=Mode.SUBTRACT)
            with Locations(*so_pts):
                Circle(PCB_HOLE_D / 2, mode=Mode.SUBTRACT)
            # notch in the -Y edge for the battery leads
            edge = -(W / 2 - WALL - PCB_GAP)
            with Locations((fx((NOTCH_FROM + NOTCH_TO) / 2), edge + NOTCH_DEPTH / 2 - 0.5)):
                Rectangle(NOTCH_TO - NOTCH_FROM, NOTCH_DEPTH + 1.0, mode=Mode.SUBTRACT)
        extrude(amount=m["PCB_T"])
    p["PCB"] = pcb.part

    with BuildPart() as sw:                       # key switches: body + pins through the board
        for x, y in m["KEY_XY"]:
            with Locations((x, y, top)):
                Box(6, 6, 3.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
            with Locations((x, y, bot)):
                with GridLocations(2 * SW_PIN_X, 2 * SW_PIN_Y, 2, 2):
                    Cylinder(0.5, m["PIN_PROTRUDE"] + m["PCB_T"],
                             align=(Align.CENTER, Align.CENTER, Align.MAX))
    p["key switches"] = sw.part

    with BuildPart() as screws:                   # M2 board screws, shank at the pilot diameter
        for x, y in so_pts:
            with Locations((x, y, top)):
                Cylinder(HEAD_D / 2, HEAD_H, align=(Align.CENTER, Align.CENTER, Align.MIN))
                Cylinder(m["SO_HOLE_D"] / 2, SCREW_L, align=(Align.CENTER, Align.CENTER, Align.MAX))
    p["board screws"] = screws.part

    with BuildPart() as cell:
        with Locations((m["BATT_X"], 0, m["FLOOR_TOP"])):
            Box(m["BATT_L"], m["BATT_W"], m["BATT_T"], align=(Align.CENTER, Align.CENTER, Align.MIN))
        fillet(cell.edges().filter_by(Axis.X), radius=1.5)
    p["battery"] = cell.part

    # USB-C: stadium shell (face recessed), signal pads at its rear, shell legs through the board
    face_x = -L / 2 + m["USB_RECESS"]
    uw = lambda fx_, fy_: (face_x + (USB_FACE_FY - fy_), fx_)
    with BuildPart() as usb:
        with BuildSketch(Plane(origin=(face_x, 0, top + 3.26 / 2), x_dir=(0, 1, 0), z_dir=(1, 0, 0))):
            SlotOverall(8.94, 3.26)
        extrude(amount=7.3)
    p["USB-C"] = usb.part
    usb_rear = uw(0, -4.045 - 0.725)[0]
    usb_sh_front = uw(0, 1.05 + 0.8)[0]

    # IR LEDs from the footprint, dome tips LED_PROUD beyond the front face
    tip_x = L / 2 + m["LED_PROUD"]
    leds = None
    for yc in (-m["LED_PITCH"] / 2, m["LED_PITCH"] / 2):
        with BuildPart(Plane(origin=(tip_x, yc, top + 3.0), z_dir=(1, 0, 0))) as led:
            with Locations((0, 0, -2.5)):
                Sphere(2.5)
                Cylinder(2.5, 8.6 - 2.5 - 1.0, align=(Align.CENTER, Align.CENTER, Align.MAX))
            with Locations((0, 0, -8.6 + 1.0)):
                Cylinder(2.9, 1.0, align=(Align.CENTER, Align.CENTER, Align.MAX))
        leds = led.part if leds is None else leds + led.part
    p["IR LEDs"] = leds
    led_pad_d = L / 2 - (tip_x - 9.87)            # pads, mm from the front

    # battery connector, mating plug, and the lead path down through the board notch
    p["battery JST"] = Pos(fx(JST_MOUTH_D + JST_DEPTH / 2), JST_Y, top) * Box(
        JST_DEPTH, JST_W, JST_H, align=(Align.CENTER, Align.CENTER, Align.MIN))
    p["battery plug"] = Pos(fx(JST_MOUTH_D - PLUG_L / 2), JST_Y, top) * Box(
        PLUG_L, JST_W, PLUG_H, align=(Align.CENTER, Align.CENTER, Align.MIN))
    edge = -(W / 2 - WALL - PCB_GAP)
    n_mid = (NOTCH_FROM + NOTCH_TO) / 2
    y_in = edge + NOTCH_DEPTH / 2              # lead centre line inside the notch
    plug_front = JST_MOUTH_D - PLUG_L
    batt_back = L / 2 - (m["BATT_X"] - m["BATT_L"] / 2)
    leads = (
        # forward out of the plug, on top of the board
        Pos(fx((plug_front + n_mid) / 2), JST_Y, top) * Box(plug_front - n_mid + LEAD_W, LEAD_W, LEAD_H,
                                                           align=(Align.CENTER, Align.CENTER, Align.MIN))
        # across to the notch
        + Pos(fx(n_mid), (JST_Y + y_in) / 2, top) * Box(LEAD_W, JST_Y - y_in + LEAD_W, LEAD_H,
                                                       align=(Align.CENTER, Align.CENTER, Align.MIN))
        # down through the notch to the floor
        + Pos(fx(n_mid), y_in, m["FLOOR_TOP"]) * Box(LEAD_W, LEAD_W, top + LEAD_H - m["FLOOR_TOP"],
                                                    align=(Align.CENTER, Align.CENTER, Align.MIN))
        # under the board, forward to the cell's back end
        + Pos(fx((n_mid + batt_back) / 2), y_in, m["FLOOR_TOP"]) * Box(n_mid - batt_back, LEAD_W, LEAD_H,
                                                                       align=(Align.CENTER, Align.CENTER, Align.MIN)))
    p["battery leads"] = leads

    # nRF24 on its socket, antenna end forward
    hdr_d = NRF_BACK - NRF_HDR_FROM_END
    z_mod = top + NRF_SOCKET_H + NRF_SPACER_H
    p["nRF socket"] = Pos(fx(hdr_d), 0, top) * Box(5.1, 10.2, NRF_SOCKET_H,
                                                   align=(Align.CENTER, Align.CENTER, Align.MIN))
    p["nRF module"] = (Pos(fx(hdr_d), 0, top + NRF_SOCKET_H) * Box(2.5, 10.2, NRF_SPACER_H,
                                                                   align=(Align.CENTER, Align.CENTER, Align.MIN))
                       + Pos(fx(NRF_BACK - NRF_L / 2), 0, z_mod) * Box(NRF_L, NRF_W, NRF_PCB_T,
                                                                      align=(Align.CENTER, Align.CENTER, Align.MIN))
                       + Pos(fx(NRF_BACK - 9), 0, z_mod + NRF_PCB_T) * Box(8, 10, NRF_PARTS_H,
                                                                          align=(Align.CENTER, Align.CENTER, Align.MIN))
                       # crystal can beside the chip; its side (+-Y) is approximate, the height is measured
                       + Pos(fx(NRF_BACK - NRF_XTAL_FROM_END), NRF_XTAL_Y, z_mod + NRF_PCB_T)
                       * Box(NRF_XTAL_L, NRF_XTAL_W, NRF_XTAL_H, align=(Align.CENTER, Align.CENTER, Align.MIN)))
    nrf_top = z_mod + NRF_PCB_T + max(NRF_PARTS_H, NRF_XTAL_H)

    # ESP32 across the board, antenna end at the -Y board edge (rotated 2026-11-13: its RTC/key pins
    # then face the keys and its SPI/UART pins face the nRF24 socket and CP2102N)
    edge_y = W / 2 - WALL - PCB_GAP
    p["ESP32"] = Pos(fx(ESP_FRONT + ESP_W / 2), -(edge_y - ESP_L / 2), top) * Box(
        ESP_W, ESP_L, ESP_H, align=(Align.CENTER, Align.CENTER, Align.MIN))

    # A/B: side-actuated switch + printed slider (knob, retaining plate, blade, fork)
    bx, by, bh = m["AB_SW_BODY"]
    ax_, ay_w, ah = m["AB_SW_ACT"]
    sw_x, pos_a = fx(m["AB_FROM_FRONT"]), m["AB_POS_A"]
    p["A/B switch"] = (Pos(sw_x, 0, top) * Box(bx, by, bh, align=(Align.CENTER, Align.CENTER, Align.MIN))
                       + Pos(sw_x - bx / 2 - ax_ / 2, pos_a, top + bh / 2 - ah / 2)
                       * Box(ax_, ay_w, ah, align=(Align.CENTER, Align.CENTER, Align.MIN)))
    # Slider: built in remote_box.py (the printed part), at position A
    p["A/B slider"] = m["ab_slider"]
    notch_top = m["AB_NOTCH_TOP"]
    # the switch's four mounting tabs (KiCad SW_SPDT_PCM12, rotated -90 on the board): the back pair
    # sits beside the block's path, with solder fillets on them
    tabs = [(dx, sy * 3.65) for dx in (-1.43, 0.78) for sy in (-1, 1)]
    p["A/B switch"] = p["A/B switch"] + Part(children=[
        Pos(sw_x + dx, dy, top) * Box(0.8, 1.0, 0.3, align=(Align.CENTER, Align.CENTER, Align.MIN))
        for dx, dy in tabs])
    # the three signal leads and their solder, on the body's front face (toward the IR end), one strip
    p["A/B switch"] = p["A/B switch"] + Pos(sw_x + bx / 2, 0, top) * Box(
        m["AB_LEAD_L"], by, m["AB_LEAD_H"], align=(Align.MIN, Align.CENTER, Align.MIN))
    ab_info = {"notch_top": notch_top, "board_top": top, "act_top": top + bh / 2 + ah / 2,
               "act_bot": top + bh / 2 - ah / 2, "tabs": [(sw_x + dx, dy) for dx, dy in tabs]}

    # SETUP: 5 mm tactile switch on the board's underside, plunger down
    p["SETUP switch"] = Pos(fx(m["SETUP_FROM_FRONT"]), m["SETUP_Y"], bot) * Box(
        6, 6, 5, align=(Align.CENTER, Align.CENTER, Align.MAX))

    # indicator: 5 mm LED seated flush on the board, light pipe pressed into the key face above it
    ix, led_r = fx(m["IND_FROM_FRONT"]), m["IND_LED_D"] / 2
    led_tip = top + m["IND_LED_H"]
    p["indicator LED"] = (Pos(ix, 0, top) * Cylinder(led_r, m["IND_LED_H"] - led_r,
                                                      align=(Align.CENTER, Align.CENTER, Align.MIN))
                          + Pos(ix, 0, led_tip - led_r) * Sphere(led_r))
    face_top = m["Z_TOP"]
    p["light pipe"] = (Pos(ix, 0, face_top) * Cylinder(m["PIPE_D"] / 2, m["PIPE_L"],
                                                       align=(Align.CENTER, Align.CENTER, Align.MAX))
                       + Pos(ix, 0, face_top) * Cylinder(m["PIPE_HEAD_D"] / 2, m["PIPE_HEAD_H"],
                                                         align=(Align.CENTER, Align.CENTER, Align.MIN)))
    pipe_bottom = face_top - m["PIPE_L"]

    caps_all = None
    for cap in m["caps"].values():
        caps_all = cap if caps_all is None else caps_all + cap
    p["keycaps"] = caps_all

    info = {"usb_rear_d": L / 2 - usb_rear, "usb_sh_front_x": usb_sh_front,
            "board_back_x": -L / 2 + WALL + PCB_GAP, "hdr_d": hdr_d, "nrf_top": nrf_top,
            "led_pad_d": led_pad_d, "sw_x": sw_x, "body": (bx, by, bh),
            "ind_led_tip": led_tip, "pipe_bottom": pipe_bottom, "ab": ab_info}
    return p, info


# parts that touch or pass through each other by design
ALLOWED = [{"key switches", "PCB"}, {"A/B switch", "PCB"}, {"A/B slider", "PCB"}, {"SETUP switch", "PCB"},
           {"indicator LED", "PCB"}, {"keycaps", "key switches"},
           {"battery leads", "battery plug"}, {"battery leads", "battery"}]


def check(m, p, info):
    """Run every fit check. Returns a list of failure messages (empty = all pass)."""
    fails, out = [], []
    bottom, top = m["bottom"], m["top"]
    shells = bottom + top
    L, W, WALL = m["L"], m["W"], m["WALL"]
    fx = lambda d: L / 2 - d

    def ok(cond, msg):
        out.append(("  ok   " if cond else "  FAIL ") + msg)
        if not cond:
            fails.append(msg)

    ok(bottom.is_valid and top.is_valid, "shells are valid solids")
    # each printed part one solid: a loose piece (the top shell's lip, until 2026-11-26) still passes
    # every overlap check, because the checks treat a part's pieces together
    printed = {"bottom shell": bottom, "top shell": top, "A/B slider": m["ab_slider"],
               **{f"cap {n}": c for n, c in m["caps"].items()}}
    loose = {n: len(s.solids()) for n, s in printed.items() if len(s.solids()) != 1}
    ok(not loose, "each printed part is one solid, nothing loose" +
       (f" (pieces: {', '.join(f'{n} {k}' for n, k in loose.items())})" if loose else ""))
    ok(ov(bottom, top) < 1e-6, "shells don't overlap")
    for n, part in p.items():
        ok(ov(part, shells) < 1e-6, f"{n} clears both shells")
    bad = [(a, b) for a, b in combinations(p, 2) if {a, b} not in ALLOWED and ov(p[a], p[b]) > 1e-6]
    ok(not bad, f"parts clear each other {bad or ''}")
    # board edge to the walls, measured: the shells within the board's thickness (standoffs are below)
    zb = m["Z0"] + m["PCB_BOT_Z"]
    slab = Pos(0, 0, zb + 0.01) * Box(L + 2, W + 2, m["PCB_T"] - 0.02, align=(Align.CENTER, Align.CENTER, Align.MIN))
    edge_gap = p["PCB"].distance_to(shells & slab)
    ok(edge_gap >= MIN_PCB_GAP - 0.01, f"board edge to the walls >= {MIN_PCB_GAP} mm ({edge_gap:.2f})")

    # key face
    def stadium(d, y, lx, wy, grow=0.0, r=None):
        lx, wy = lx + 2 * grow, wy + 2 * grow
        rad = min(lx, wy) / 2 - 0.01 if r is None else min(r + grow, min(lx, wy) / 2 - 0.01)
        return Pos(fx(d), y) * RectangleRounded(lx, wy, rad)
    holes = {n: stadium(*v, grow=m["CAP_CLEAR"], r=m["KEY_CORNER_R"].get(n)) for n, v in m["KEY_HOLES"].items()}
    # a key whose outline is a circle can turn in its hole (and its legend with it)
    round_keys = [n for n, (d, y, lx, wy) in m["KEY_HOLES"].items()
                  if abs(lx - wy) < 0.01 and m["KEY_CORNER_R"].get(n, 99) >= min(lx, wy) / 2 - 0.5]
    ok(not round_keys, f"no keycap is round, so none can turn in its hole {round_keys or ''}")
    holes["A/B"] = stadium(*m["AB_SLOT"])
    holes["indicator"] = Pos(fx(m["IND_FROM_FRONT"]), 0) * Circle(m["PIPE_HOLE_D"] / 2)
    web, a, b = min((holes[a].distance_to(holes[b]), a, b) for a, b in combinations(holes, 2))
    ok(web >= MIN_WEB, f"key face web >= {MIN_WEB} mm (thinnest {web:.1f}, {a}-{b})")

    # indicator light pipe (Bivar PLP2-250) over the flush-mounted LED
    gap = info["pipe_bottom"] - info["ind_led_tip"]
    ok(m["PIPE_GAP_MIN"] <= gap <= m["PIPE_GAP_MAX"],
       f"light pipe clears the indicator LED (gap {gap:.2f} mm; want {m['PIPE_GAP_MIN']}-{m['PIPE_GAP_MAX']})")
    ok(m["PIPE_PANEL_MIN"] <= m["TOP_T"] <= m["PIPE_PANEL_MAX"],
       f"key face thickness {m['TOP_T']} mm within the light pipe's panel range "
       f"{m['PIPE_PANEL_MIN']}-{m['PIPE_PANEL_MAX']} mm")

    # keycaps
    caps = m["caps"]
    travel = m["CAP_PLAY"] + 0.25 + 0.2
    ok(all(c.is_valid for c in caps.values()), "keycaps are valid solids")
    ok(not [1 for a, b in combinations(caps, 2) if ov(caps[a], caps[b]) > 1e-6], "keycaps clear each other")
    # UP and DOWN sit either side of the rib (2026-11-26): their nearest points are the flanges under it
    ok(m["ARROW_RIB"] >= MIN_WEB, f"rib between the arrow caps >= {MIN_WEB} mm ({m['ARROW_RIB']})")
    arrow_gap = caps["UP"].distance_to(caps["DOWN"])
    ok(arrow_gap >= 1.0 - 1e-6, f"arrow caps >= 1.0 mm apart, flanges included ({arrow_gap:.2f})")
    blocked = [n for n, c in caps.items() if ov(c.moved(Location((0, 0, -travel))), shells) > 1e-6]
    ok(not blocked, f"keycaps free when pressed {travel:.2f} mm {blocked or ''}")
    # play at rest, measured: lowest point of each cap over its switch vs the plunger top
    play = []
    for n, c in caps.items():
        d, y = m["SWITCHES"][n]
        probe = Pos(L / 2 - d, y, m["PLUNGER_TOP"]) * Cylinder(1.75, 5, align=(Align.CENTER, Align.CENTER, Align.MIN))
        x = c & probe
        play.append(x.bounding_box().min.Z - m["PLUNGER_TOP"] if x is not None else 99)
    ok(min(play) >= m["CAP_PLAY"] - 0.01, f"keycap play over the plungers at rest {min(play):.2f}-{max(play):.2f} mm "
       f"(design {m['CAP_PLAY']})")
    loose = [n for n, c in caps.items() if ov(c.moved(Location((0, 0, 0.05))), top) < 1e-6]
    ok(not loose, f"keycaps retained by the face {loose or ''}")
    unfilled = [n for n, f in m["legend_fill"].items() if f is None or f.volume < 0.1]
    ok(m["LEGEND_DEPTH"] >= 0.8, f"legend depth >= 0.8 mm for MJF ({m['LEGEND_DEPTH']})")
    ok(not unfilled, f"every keycap legend is cut {unfilled or ''}")

    # A/B slider at both ends of its travel
    bx, by, bh = info["body"]
    body = Pos(info["sw_x"], 0, m["Z0"] + m["PCB_TOP_Z"]) * Box(bx, by, bh, align=(Align.CENTER, Align.CENTER, Align.MIN))
    for dy, end in ((0, "A"), (m["AB_POS_B"] - m["AB_POS_A"], "B")):
        s = p["A/B slider"].moved(Location((0, dy, 0)))
        ok(ov(s, body) < 1e-6 and ov(s, top) < 1e-6, f"A/B slider clear at the {end} end")
    # the notch grips the actuator: clear of it at rest, but it can't move more than the play
    ax_, ay_w, ah = m["AB_SW_ACT"]
    t0 = m["Z0"] + m["PCB_TOP_Z"]
    act = Pos(info["sw_x"] - bx / 2 - ax_ / 2, m["AB_POS_A"], t0 + bh / 2 - ah / 2) * Box(
        ax_, ay_w, ah, align=(Align.CENTER, Align.CENTER, Align.MIN))
    s, nudge = p["A/B slider"], m["AB_NOTCH_PLAY"] + 0.05
    ok(ov(s, act) < 1e-6 and all(ov(s, act.moved(Location((0, d, 0)))) > 1e-6 for d in (nudge, -nudge)),
       f"A/B notch holds the actuator (play {m['AB_NOTCH_PLAY']} mm each side)")
    # board-riding slider: foot on the board, clear of the switch's mounting tabs, still engaged lifted
    ab = info["ab"]
    for dy, end in ((0, "A"), (m["AB_POS_B"] - m["AB_POS_A"], "B")):
        s_ = p["A/B slider"].moved(Location((0, dy, 0)))
        near = min(s_.distance_to(Pos(x, y, ab["board_top"]) * Box(
            0.8, 1.0, 0.3, align=(Align.CENTER, Align.CENTER, Align.MIN))) for x, y in ab["tabs"])
        ok(near >= m["AB_TAB_CLEAR"] - 0.005, f"A/B foot clears the switch's mounting-tab pads at the {end} end "
           f"({near:.2f} mm; want >= {m['AB_TAB_CLEAR']})")
    # support pad under the foot: centred under it, clear of the switch's locating-peg holes
    px, py = m["AB_PAD_XY"]
    foot_x = info["sw_x"] - m["AB_KNOB_SHIFT"]
    ok(abs(px - foot_x) < 0.01 and abs(py) < 0.01, "A/B support pad centred under the slider's foot")
    peg = min(((px - (info["sw_x"] - 0.33)) ** 2 + (py - sy * 1.5) ** 2) ** 0.5 for sy in (-1, 1))
    peg_gap = peg - m["PAD_D"] / 2 - 0.45
    ok(peg_gap >= 0.5, f"A/B support pad clear of the switch's locating-peg holes ({peg_gap:.2f} mm)")
    pad = Pos(px, py, m["FLOOR_TOP"]) * Cylinder(m["PAD_D"] / 2, m["PAD_H"], align=(Align.CENTER, Align.CENTER, Align.MIN))
    ok(ov(pad, bottom) > pad.volume - 0.01 and ov(pad, p["PCB"]) < 1e-6,
       f"A/B support pad is part of the bottom shell, {m['PAD_SHORT']} mm under the board")
    roof = ab["notch_top"] - ab["act_top"]
    ok(roof >= 0.5, f"A/B notch roof clear of the actuator's top ({roof:.2f} mm)")
    lifted = p["A/B slider"].moved(Location((0, 0, m["AB_FACE_PLAY"])))
    ok(ov(lifted, top) < 1e-3 and all(ov(lifted, act.moved(Location((0, d, 0)))) > 1e-6
                                      for d in (nudge, -nudge)),
       f"A/B notch still holds the actuator with the slider lifted against the face ({m['AB_FACE_PLAY']} mm)")
    # saddle (proposed 2026-12-11): probed on the printed part, not taken from the constants
    sx, body_front, body_back = info["sw_x"], info["sw_x"] + bx / 2, info["sw_x"] - bx / 2
    s = p["A/B slider"]
    # probe only the switch body's height band, below the saddle's bridge and the plate, which both
    # span the whole switch
    probe = lambda x0, x1: s & (Pos((x0 + x1) / 2, 0, t0) * Box(
        x1 - x0, 40, bh, align=(Align.CENTER, Align.CENTER, Align.MIN)))
    block = probe(body_back - 5, body_back)          # the notched block, behind the switch
    block_front = block.bounding_box().max.X
    overlap = m["AB_SW_ACT"][0] - (body_back - block_front)
    if m["AB_SADDLE"]:
        front = probe(body_front, body_front + 5)        # the front leg
        fb = front.bounding_box() if front is not None else None
        ok(fb is not None, "A/B saddle's front leg present")
        if fb is not None:
            clear = fb.min.X - body_front
            back_gap = body_back - block_front
            ok(0.1 - 1e-3 <= clear <= 0.3, f"A/B saddle: front leg {clear:.2f} mm in front of the switch body, "
               f"block {back_gap:.2f} mm behind it, at rest (front: want 0.1-0.3)")
            # the bridge over the can: probed straight above the body
            over = s & (Pos(sx, 0, t0) * Box(bx, 40, 20, align=(Align.CENTER, Align.CENTER, Align.MIN)))
            roof = over.bounding_box().min.Z - (t0 + bh) if over is not None else -1
            ok(roof >= 0.2 - 1e-3 and all(ov(s.moved(Location((0, dy, 0))), body) < 1e-6
                                         for dy in (0, m["AB_POS_B"] - m["AB_POS_A"])),
               f"A/B saddle bridges the switch ({roof:.2f} mm over the can) at both ends of travel")
            leads = Pos(body_front, 0, t0) * Box(m["AB_LEAD_L"], by, m["AB_LEAD_H"],
                                                 align=(Align.MIN, Align.CENTER, Align.MIN))
            lift = fb.min.Z - (t0 + m["AB_LEAD_H"])
            ok(lift >= m["AB_LEAD_LIFT"] - 1e-3 and all(
                ov(s.moved(Location((0, dy, 0))), leads) < 1e-6 for dy in (0, m["AB_POS_B"] - m["AB_POS_A"])),
               f"A/B saddle's front leg clears the switch's leads at both ends ({lift:.2f} mm above them)")
            # bearing band: where the leg's inner face is flat, probed in a 0.05 mm slice at that face
            # (a chamfer or rounding on its bottom edge would shrink it)
            face = s & (Pos(fb.min.X, 0, t0) * Box(0.05, 40, bh, align=(Align.MIN, Align.CENTER, Align.MIN)))
            band = t0 + bh - face.bounding_box().min.Z if face is not None else 0.0
            ok(band >= 0.5, f"A/B saddle's front leg bears flat on the body's face over {band:.2f} mm "
               f"(want >= 0.5)")
            # worst case: the slider drifts back until the front leg touches the body; the notch must
            # still hold the actuator
            moved_back = s.moved(Location((-clear, 0, 0)))
            held = (ov(moved_back, body) < 1e-3 and all(ov(moved_back, act.moved(Location((0, d, 0)))) > 1e-6
                                                        for d in (nudge, -nudge)))
            left = overlap - clear
            ok(held and left >= 0.5, f"A/B notch keeps {left:.2f} mm of the actuator with the front leg against "
               f"the body (want >= 0.5; {overlap:.2f} at rest)")
    else:
        out.append(f"  --   A/B saddle off (case-rev1 slider): {overlap:.2f} mm of actuator in the notch "
                   f"at rest, nothing stops the foot drifting back")
    # tilt: how far the slider can rock front-to-back, and how far that moves its foot off the actuator.
    # Slow (minutes), so only with --tilt.
    if not TILT:
        out.append("  --   A/B tilt scan skipped (run with --tilt)")
    else:
        t = tilt_scan(m, p, info, block_front, overlap)
        for line in t["lines"]:
            out.append("  --   " + line)
        if t["error"]:
            ok(False, t["error"])
        elif m["AB_SADDLE"]:
            ok(t["left"] >= 0.5, f"A/B slider tipped as far as it goes ({t['max']:.1f} deg, stopped by "
               f"{t['cause']}) still holds {t['left']:.2f} mm of the actuator (want >= 0.5)")
        else:
            out.append(f"  --   A/B case-rev1 slider: tips to {t['max']:.1f} deg (stopped by {t['cause']}); "
                       + (f"loses the actuator from {t['lost']:.1f} deg" if t["lost"] is not None
                          else f"keeps {t['left']:.2f} mm of the actuator"))

    # end walls: openings on the flat part, USB pads on the board, routing room, heights
    flat = W / 2 - m["CORNER_R"]
    led_edge = m["LED_PITCH"] / 2 + m["LED_HOLE_D"] / 2 + m["LED_CSK"]
    ok(led_edge <= flat - 0.5, f"IR LED countersinks on the flat front wall (+-{led_edge:.1f} of +-{flat:.1f})")
    ok(m["USB_W"] / 2 <= flat - 0.5, "USB-C opening on the flat back wall")
    ok(m["USB_POCKET_W"] / 2 <= flat - 0.5, "USB-C plug pocket on the flat back wall")
    chg_lo, chg_hi = m["CHG_Y"] - m["CHG_HOLE_D"] / 2, m["CHG_Y"] + m["CHG_HOLE_D"] / 2
    ok(chg_hi <= flat - 0.5, f"charge LED window on the flat back wall ({chg_hi:.1f} of +-{flat:.1f})")
    ok(chg_lo - m["USB_POCKET_W"] / 2 >= 0.5,
       f"charge LED window clear of the USB-C pocket >= 0.5 mm ({chg_lo - m['USB_POCKET_W'] / 2:.2f})")
    ok(m["Z0"] + m["CHG_Z"] + m["CHG_HOLE_D"] / 2 <= m["SPLIT"] - 0.5,
       "charge LED window in the bottom shell, below the split")
    ok(m["WALL"] - m["USB_POCKET_DEPTH"] >= 0.8,
       f"wall left behind the USB-C pocket >= 0.8 mm ({m['WALL'] - m['USB_POCKET_DEPTH']:.1f})")
    # a 12 x 6.5 mm plug housing with 2 mm corners (a common size) can sink in by the recess
    plug_face = Plane(origin=(-L / 2 - 0.01, 0, m["Z0"] + m["USB_Z"]), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    plug = extrude(plug_face * RectangleRounded(12.0, 6.5, 2.0), amount=m["USB_RECESS"] - 0.02)
    ok(ov(plug, bottom + top) < 1e-6, "a 12 x 6.5 mm plug housing (2 mm corners) fits the pocket")
    ok(info["usb_sh_front_x"] > info["board_back_x"] + 0.3, "USB-C shell-leg pads on the board")
    gap = info["usb_rear_d"] - (info["hdr_d"] + 1.27 + 0.85)
    ok(gap >= MIN_USB_ROUTING, f"USB-C routing room to the nRF socket >= {MIN_USB_ROUTING} mm ({gap:.1f})")
    batt_back = m["L"] / 2 - (m["BATT_X"] - m["BATT_L"] / 2)
    ok(info["hdr_d"] - 2.55 > batt_back, "nRF socket pins clear of the battery")
    ok(JST_MOUTH_D > batt_back + 2, "battery JST pins clear of the battery")
    # J102's body hangs over the board's post notch; the relief flat on that corner post keeps it clear
    px, py = m["POSTS"][0]
    zb = m["Z0"] + m["PCB_TOP_Z"]
    post = (bottom + top) & (Pos(px, py, zb + 5) * Box(8, 8, 10))
    jst_gap = p["battery JST"].distance_to(post)
    ok(jst_gap >= 0.8, f"battery connector clears its corner post >= 0.8 mm ({jst_gap:.2f})")
    wall = (m["BOSS_D"] - m["CB_D"]) / 2
    ok(wall >= 1.0 - 1e-6, f"corner post wall round the counterbore >= 1.0 mm, JLC's minimum ({wall:.2f})")
    ok(m["CB_D"] - HEAD_D >= 0.6, f"screw head clears its counterbore ({(m['CB_D'] - HEAD_D) / 2:.2f} mm per side)")
    # Screw holes, probed in the geometry (not just the constants): the pilot cut once missed all four
    # top bosses while every check here still passed (2026-11-21 to 2026-11-26).
    def solid_frac(r, z0, z1, x, y, shape):
        probe = Pos(x, y, z0) * Cylinder(r, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return ov(probe, shape) / probe.volume

    split, z_0 = m["SPLIT"], m["Z0"]
    seat = split - m["CB_TOP_BELOW_SPLIT"]
    bad = []
    for x, y in m["POSTS"]:
        if solid_frac(m["PILOT_D"] / 2 - 0.1, split + 0.2, split + m["PILOT_DEPTH"] - 0.2, x, y, top) > 0.01:
            bad.append(f"no pilot in the top boss at ({x:+.1f}, {y:+.1f})")
        ring = solid_frac(m["BOSS_D"] / 2 - 0.2, split + 0.2, split + m["PILOT_DEPTH"] - 0.2, x, y, top)
        pilot_share = (m["PILOT_D"] / (m["BOSS_D"] - 0.4)) ** 2
        if ring < 1 - pilot_share - 0.10:   # 0.10: the J102 post's relief flat takes ~4 %
            bad.append(f"top boss at ({x:+.1f}, {y:+.1f}) isn't solid round its pilot")
        if solid_frac(m["SCREW_CLEAR_D"] / 2 - 0.1, seat + 0.1, split - 0.1, x, y, bottom) > 0.01:
            bad.append(f"screw clearance hole blocked at ({x:+.1f}, {y:+.1f})")
        if solid_frac(m["CB_D"] / 2 - 0.1, z_0 + 0.1, seat - 0.1, x, y, bottom) > 0.01:
            bad.append(f"counterbore blocked at ({x:+.1f}, {y:+.1f})")
        if solid_frac(m["CB_D"] / 2 - 0.1, seat + 0.1, seat + 0.5, x, y, bottom) < 0.3:
            bad.append(f"no screw-head seat at ({x:+.1f}, {y:+.1f})")
    so_top = m["FLOOR_TOP"] + m["SO_H"]
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * m["SO_X"], sy * m["SO_Y"]
            if solid_frac(m["SO_HOLE_D"] / 2 - 0.1, so_top - m["SO_H"] + 0.3, so_top - 0.1, x, y, bottom) > 0.01:
                bad.append(f"no pilot in the board standoff at ({x:+.1f}, {y:+.1f})")
    for msg in bad:
        ok(False, msg)
    ok(not bad, "screw holes present in the geometry: 4 top-boss pilots, 4 clearance holes and counterbores "
                "with seats, 4 standoff pilots")
    win = (m["CB_D"] / 2) ** 2 - m["POST_WINDOW_D"] ** 2
    ok(win > 0, f"J102 post: the flat opens a window into the counterbore, no thin skin "
       f"({2 * max(win, 0) ** 0.5:.1f} mm wide)")
    ok(m["POST_WINDOW_BELOW_SEAT"] > 0, "J102 post: the window stops below the screw-head seat")
    ok(m["POST_RELIEF_BELOW"] >= 1.0,
       f"post relief runs >= 1 mm below the top of the board's standoffs ({m['POST_RELIEF_BELOW']:.1f})")
    ribs, cell = m["batt_ribs"], p["battery"]
    ok(ribs.is_valid and ov(ribs, cell) < 1e-6, "battery ribs clear the cell")
    ok(abs(ov(ribs, bottom) - ribs.volume) < 1e-3, "battery ribs are part of the bottom shell")
    play = min(cell.distance_to(r) for r in ribs.solids())
    ok(0.3 <= play <= 1.0, f"battery located by the ribs (play {play:.2f} mm per side)")
    near = min(ribs.distance_to(Pos(x, y, m["FLOOR_TOP"]) * Cylinder(m["PAD_D"] / 2, 1,
               align=(Align.CENTER, Align.CENTER, Align.MIN))) for x, y in m["KEY_XY"])
    ok(near >= 1.0, f"battery ribs clear of the key pads ({near:.1f} mm)")
    so_near = min(ribs.distance_to(Pos(sx * m["SO_X"], sy * m["SO_Y"], m["FLOOR_TOP"]) * Cylinder(
        m["SO_D"] / 2, 1, align=(Align.CENTER, Align.CENTER, Align.MIN))) for sx in (-1, 1) for sy in (-1, 1))
    ok(so_near >= 1.0, f"battery ribs clear of the board standoffs ({so_near:.1f} mm)")
    for n in ("battery leads", "SETUP switch", "key switches", "PCB"):
        ok(ov(ribs, p[n]) < 1e-6, f"battery ribs clear the {n}")
    rib_top = m["FLOOR_TOP"] + m["BATT_RIB_H"]
    ok(rib_top < m["Z0"] + m["PCB_BOT_Z"] - m["PIN_PROTRUDE"] - 0.5,
       "battery ribs below the pin-tip zone")
    lead_in_notch = ov(p["battery leads"], p["PCB"]) < 1e-6
    ok(lead_in_notch, "battery leads pass through the board notch without touching the board")
    head = m["FACE_UNDER"] - info["nrf_top"]
    ok(head >= 0.5, f"nRF24 module under the key face (clearance {head:.1f} mm; want >= 0.5)")
    return fails, out


# Placeholders that the real board's STEP replaces in the view. The rest stay: they have no model on
# the board (USB-C J101's model is missing from KiCad's library), or aren't on the board at all.
BOARD_REPLACES = {"PCB", "key switches", "IR LEDs", "ESP32", "A/B switch", "SETUP switch",
                  "indicator LED", "nRF socket", "battery JST"}


TILT = False            # --tilt: run the A/B slider tilt scan (slow) and print it angle by angle


def tilt_scan(m, p, info, block_front, overlap, step=0.5, max_deg=20.0):
    """Rock the A/B slider (at position A) front-to-back in the direction that swings its foot off the
    actuator: knob top toward the IR end, foot toward the buttons. The slider turns about its foot's
    front bottom edge (the edge it rocks on, sitting on the board) and is free to slide along the
    remote; lifting off the board isn't searched. At each angle, find the slider positions that touch
    nothing (top shell, board, switch with its leads, keycaps), and from them the furthest the foot
    can drift back. Returns the largest angle, what stops it, the drift there, the actuator left in
    the notch, and the angle at which the notch loses the actuator (None if it never does)."""
    from math import sin, radians
    s = p["A/B slider"]
    t0 = m["Z0"] + m["PCB_TOP_Z"]
    pivot = Axis((block_front, 0, t0), (0, 1, 0))
    sb = s.bounding_box()
    region = Pos((sb.min.X + sb.max.X) / 2, (sb.min.Y + sb.max.Y) / 2, t0 - 0.5) * Box(
        sb.max.X - sb.min.X + 8, sb.max.Y - sb.min.Y + 6, sb.max.Z - t0 + 2,
        align=(Align.CENTER, Align.CENTER, Align.MIN))
    obstacles = {}
    for name, obj in (("top shell", m["top"]), ("board", p["PCB"]), ("switch", p["A/B switch"]),
                      ("keycaps", p["keycaps"])):
        clip = obj & region
        if clip is not None and clip.volume > 1e-6:
            obstacles[name] = clip
    h_slot = m["FACE_UNDER"] + m["TOP_T"] / 2 - t0      # middle of the slot, above the pivot

    def hits(deg, dx):
        moved = s.rotate(pivot, deg).moved(Location((dx, 0, 0)))
        return {n: v for n, o in obstacles.items() if (v := ov(moved, o)) > 1e-4}

    def free_dx(deg):
        dx0 = -h_slot * sin(radians(deg))               # keeps the knob centred in the slot
        for off in (0, -0.05, 0.05, -0.1, 0.1, -0.15, 0.15, -0.2, 0.2, -0.3, 0.3):
            if not hits(deg, dx0 + off):
                return dx0 + off
        return None

    def back_limit(deg, dx_free):                       # furthest the foot can go back at this angle
        lo, hi = dx_free - 4.0, dx_free
        for _ in range(9):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if not hits(deg, mid) else (mid, hi)
        return hi

    res = {"lines": [], "error": None, "max": 0.0, "cause": "?", "left": overlap, "lost": None}
    if hits(0, 0):
        res["error"] = f"A/B tilt scan: slider touches {sorted(hits(0, 0))} at rest"
        return res
    rows, last_ok, deg = [], 0.0, 0.0
    while deg <= max_deg:
        dx = free_dx(deg)
        if dx is None:
            break
        drift = -back_limit(deg, dx)
        rows.append((deg, drift, overlap - drift))
        if res["lost"] is None and overlap - drift <= 0:
            res["lost"] = deg
        last_ok, deg = deg, deg + step
    lo, hi = last_ok, min(deg, max_deg)                 # refine the limit to 0.05 deg
    while hi - lo > 0.05 and hi > lo:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if free_dx(mid) is not None else (lo, mid)
    res["max"] = lo
    dx = free_dx(lo)
    res["drift"] = -back_limit(lo, dx)
    res["left"] = overlap - res["drift"]
    if res["lost"] is None and res["left"] <= 0:
        res["lost"] = lo
    # what stops it: the obstacles hit just past the limit, with the slider as centred as it gets
    past = lo + 0.2
    best = min(((sum(h.values()), h) for off in (0, -0.1, 0.1, -0.2, 0.2)
                if (h := hits(past, -h_slot * sin(radians(past)) + off))), key=lambda t: t[0], default=(0, {}))
    res["cause"] = " and ".join(sorted(best[1])) or f"the {max_deg:.0f} deg scan limit"
    res["lines"].append(f"A/B tilt scan ({'saddle' if m['AB_SADDLE'] else 'case-rev1'} slider): tips to "
                        f"{lo:.1f} deg, the foot then drifts {res['drift']:.2f} mm back; "
                        f"{max(res['left'], 0):.2f} of {overlap:.2f} mm of the actuator left in the notch")
    if TILT:
        res["lines"].append("   tilt deg   foot drift mm   actuator left mm")
        res["lines"] += [f"   {d:8.1f}   {dr:13.2f}   {max(lft, 0):16.2f}" for d, dr, lft in rows]
    return res


def load_board(path, m):
    """The board STEP, moved so its underside sits where the case puts the board."""
    board = import_step(str(path))
    loc = Location((0, 0, m["Z0"] + m["PCB_BOT_Z"]))
    # Move each part, not just the compound: the compound's children keep their own locations, and
    # the clash check walks the children.
    parts = [c.moved(loc) for c in (board.children or board.solids())]
    return Compound(children=parts)


def check_board(m, p, board):
    """Clash check: every solid in the real board against the case, keycaps, slider and battery.
    Returns (fails, lines)."""
    others = {"bottom shell": m["bottom"], "top shell": m["top"], "keycaps": p["keycaps"],
              "A/B slider": p["A/B slider"], "battery": p["battery"], "light pipe": p["light pipe"]}
    obb = {n: o.bounding_box() for n, o in others.items()}
    fails, out = [], []
    solids = list(board.children) if board.children else list(board.solids())
    ab_sw = next((s for s in solids if "PCM12" in (getattr(s, "label", "") or "")), None)
    for s in solids:
        sb = s.bounding_box()
        for n, o in others.items():
            if s is ab_sw and n == "A/B slider":
                continue   # checked below, at the model's actuator position
            b = obb[n]
            if (sb.max.X < b.min.X or sb.min.X > b.max.X or sb.max.Y < b.min.Y or sb.min.Y > b.max.Y
                    or sb.max.Z < b.min.Z or sb.min.Z > b.max.Z):
                continue
            v = ov(s, o)
            if v > 0.01:
                label = getattr(s, "label", "") or "?"
                c = sb.center()
                msg = (f"board part {label} at ({c.X:.1f}, {c.Y:.1f}) overlaps {n} "
                       f"by {v:.2f} mm^3")
                fails.append(msg)
                out.append("FAIL  " + msg)
    # A/B: KiCad's PCM12 model shows its actuator at one end of its travel, while the slider is
    # modelled at position A. Move the slider to the model's actuator and check the notch holds it.
    if ab_sw is not None:
        sb = ab_sw.bounding_box()
        act = ab_sw & Pos(sb.min.X, 0, 0) * Box(0.9, 40, 80, align=(Align.MIN, Align.CENTER, Align.CENTER))
        if act is None:
            msg = "A/B: couldn't find the actuator in the PCM12 model"
            fails.append(msg); out.append("FAIL  " + msg)
        else:
            dy = act.bounding_box().center().Y - m["AB_POS_A"]
            v = ov(ab_sw, p["A/B slider"].moved(Location((0, dy, 0))))
            ok = v <= 0.01
            msg = (f"A/B slider notch holds the real PCM12 actuator (slider moved {dy:+.2f} mm to the "
                   f"model's actuator; overlap {v:.2f} mm^3)")
            if not ok:
                fails.append(msg)
            out.append(("ok    " if ok else "FAIL  ") + msg)
    out.append(f"{'ok  ' if not fails else 'FAIL'}  real board: {len(solids)} parts checked against "
               f"the shells, keycaps, A/B slider, battery and light pipe")
    # margin, not just overlap: every part at least MIN_PART_CLEAR from the case and the loose parts
    near, nmin = [], 99.0
    for s in solids:
        label = getattr(s, "label", "") or "?"
        sb = s.bounding_box()
        for n, o in others.items():
            b, g = obb[n], MIN_PART_CLEAR
            if (sb.max.X < b.min.X - g or sb.min.X > b.max.X + g or sb.max.Y < b.min.Y - g
                    or sb.min.Y > b.max.Y + g or sb.max.Z < b.min.Z - g or sb.min.Z > b.max.Z + g):
                continue
            want = MIN_PART_CLEAR
            for prefix, obj, lo, _ in CLEAR_EXCEPTIONS:
                if label.startswith(prefix) and obj in (None, "shells" if n.endswith("shell") else n):
                    want = lo
            if want <= 0:
                continue
            d = s.distance_to(o)
            nmin = min(nmin, d)
            if d < want - 0.005:
                c = sb.center()
                near.append(f"{label} at ({c.X:.1f}, {c.Y:.1f}) is {d:.2f} mm from the {n} (want >= {want})")
    for msg in near:
        fails.append(msg)
        out.append("FAIL  " + msg)
    out.append(f"{'ok  ' if not near else 'FAIL'}  real board parts >= {MIN_PART_CLEAR} mm from the case and "
               f"loose parts, {len(CLEAR_EXCEPTIONS)} listed exceptions (closest checked {nmin:.2f})")
    return fails, out


def _camera(reset):
    """Viewer options: reset to the standard isometric view (for screenshots), else keep."""
    return {"reset_camera": ocp_vscode.Camera.RESET} if reset else {}


def show_assembly(m, p, explode, top_alpha, bottom_alpha, finish, reset_camera=False, board=None):
    up = Location((0, 0, explode))
    lifted = {"keycaps", "A/B slider", "light pipe"}
    objs = [m["bottom"], m["top"].moved(up)]
    names = ["bottom shell", "top shell"]
    if board is not None:
        p = {n: v for n, v in p.items() if n not in BOARD_REPLACES}
        objs.append(board)
        names.append("board (KiCad STEP)")
    if finish:
        colors = [FINISH["shell"], FINISH["shell"]] + ([None] if board is not None else [])
        alphas = [1.0, 1.0] + ([1.0] if board is not None else [])
        fill = None
        for f in m["legend_fill"].values():
            if f is not None:
                fill = f if fill is None else fill + f
        extra = {"keycaps": FINISH["key"], "A/B slider": FINISH["key"], "light pipe": FINISH["indicator"],
                 "IR LEDs": FINISH["ir"], "USB-C": FINISH["metal"]}
        for n, col in extra.items():
            if n not in p:
                continue
            objs.append(p[n].moved(up) if n in lifted else p[n]); names.append(n); colors.append(col)
            alphas.append(1.0)
        if FINISH["legend"]:
            objs.append(fill.moved(up)); names.append("legend fill"); colors.append(FINISH["legend"]); alphas.append(1.0)
        ocp_vscode.show(*objs, names=names, colors=colors, alphas=alphas, metalness=0.0, roughness=0.9,
                        **_camera(reset_camera))
        return
    palette = {"PCB": "darkgreen", "key switches": "black", "board screws": "silver", "battery": "royalblue",
               "USB-C": "silver", "IR LEDs": "lightskyblue", "nRF socket": "dimgray", "nRF module": "purple",
               "ESP32": "darkorange", "A/B switch": "orange", "A/B slider": "orange", "SETUP switch": "red",
               "indicator LED": "limegreen", "light pipe": "white", "keycaps": "dimgray", "battery JST": "white",
               "battery plug": "beige", "battery leads": "red"}
    colors, alphas = ["lightgray", "lightblue"], [bottom_alpha, top_alpha]
    if board is not None:
        colors.append(None)   # keep the STEP's own colours
        alphas.append(1.0)
    for n, part in p.items():
        objs.append(part.moved(up) if n in lifted else part)
        names.append(n); colors.append(palette[n])
        alphas.append(0.6 if n in ("PCB", "nRF module", "battery") else 1.0)
    ocp_vscode.show(*objs, names=names, colors=colors, alphas=alphas, **_camera(reset_camera))


def main():
    global NRF_SOCKET_H
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--explode", type=float, default=20.0, help="lift the top shell by this many mm")
    ap.add_argument("--top-alpha", type=float, default=0.7)
    ap.add_argument("--bottom-alpha", type=float, default=1.0)
    ap.add_argument("--finish", action="store_true", help="assembled, in the finish colours")
    ap.add_argument("--no-show", action="store_true")
    ap.add_argument("--board", type=Path, metavar="STEP",
                    help="KiCad board STEP (see above): show it and clash-check every part")
    ap.add_argument("--nrf-socket-h", type=float, metavar="MM",
                    help=f"nRF24 socket body height (default {NRF_SOCKET_H}, Samtec SLW; standard header: 8.5)")
    ap.add_argument("--sweep", nargs="+", metavar=("NAME", "VALUE"),
                    help="rebuild and check with a model constant set to each value")
    ap.add_argument("--tilt", action="store_true",
                    help="run the A/B slider's tilt scan (minutes) and print it angle by angle")
    args = ap.parse_args()
    global TILT
    TILT = args.tilt
    if args.nrf_socket_h is not None:
        NRF_SOCKET_H = args.nrf_socket_h

    if args.sweep:
        name, values = args.sweep[0], args.sweep[1:]
        any_fail = False
        for v in values:
            m = load_model({name: v})
            p, info = build_parts(m)
            fails, _ = check(m, p, info)
            any_fail |= bool(fails)
            print(f"{name} = {v}: " + ("all checks pass" if not fails else "FAIL: " + "; ".join(fails)))
        sys.exit(1 if any_fail else 0)

    m = load_model()
    p, info = build_parts(m)
    fails, out = check(m, p, info)
    board = None
    if args.board:
        board = load_board(args.board, m)
        bfails, bout = check_board(m, p, board)
        fails, out = fails + bfails, out + bout
    print("\n".join(out))
    n = sum(1 for line in out if not line.lstrip().startswith("--"))   # "--" lines are information
    print(f"\n{n - len(fails)} of {n} checks pass")
    print("\n" + "\n".join(input_warnings()))
    if not args.no_show:
        if args.finish:
            show_assembly(m, p, 0.0, 1.0, 1.0, True, board=board)
        else:
            show_assembly(m, p, args.explode, args.top_alpha, args.bottom_alpha, False, board=board)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
