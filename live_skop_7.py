# --- tredje försöket till att rita upp vågform från Rigol 1054z på skärmen ---
# --- FUNKAR! Tack till Gemini AI ---

import os
import sys
import socket
import pygame

# --- CONFIGURATION & FILE HANDLING ---
PORT = 5555
WIDTH, HEIGHT = 1200, 630
DEFAULT_IP = "192.168.10.130"

# Locate base directory whether running as .py or packaged .exe
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CONFIG_FILE = os.path.join(BASE_DIR, "rigol_ip.txt")

def load_ip():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                ip = f.read().strip()
                if ip:
                    return ip
        except Exception:
            pass
    save_ip(DEFAULT_IP)
    return DEFAULT_IP

def save_ip(ip):
    try:
        with open(CONFIG_FILE, "w") as f:
            f.write(ip.strip())
    except Exception:
        pass

TIMEBASE_STEPS = [
    5e-9, 10e-9, 20e-9, 50e-9, 100e-9, 200e-9, 500e-9,
    1e-6, 2e-6, 5e-6, 10e-6, 20e-6, 50e-6, 100e-6, 200e-6, 500e-6,
    1e-3, 2e-3, 5e-3, 10e-3, 20e-3, 50e-3, 100e-3, 200e-3, 500e-3,
    1.0, 2.0, 5.0, 10.0, 20.0, 50.0
]

VOLT_STEPS = [
    0.001, 0.002, 0.005, 0.01, 0.02, 0.05,
    0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0
]

COUPLING_MODES = ["DC", "AC", "GND"]

# --- GLOBAL STATE ---
rigol_ip = load_ip()
sock = None
connected = False
ip_input_active = False
ip_buffer = rigol_ip
error_msg = ""

current_time = 1e-3
current_volt = 1.0
current_trig = 0.0
ch1_offset = 0.0
ch1_coupling = "DC"
latest_waveform = b""
is_running = True
status_text = "Starting..."

# --- NETWORKING WITH ANTI-HANG PROTECTION ---
def connect_scope(ip):
    global sock, connected, error_msg, status_text
    if sock:
        try:
            sock.close()
        except Exception:
            pass
    try:
        new_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        new_sock.settimeout(0.8)  # Short timeout so Windows never freezes
        new_sock.connect((ip, PORT))
        new_sock.sendall(b":WAV:SOUR CHAN1\n:WAV:MODE NORM\n:WAV:FORM BYTE\n")
        sock = new_sock
        connected = True
        error_msg = ""
        status_text = f"Connected to {ip} | [I] Change IP | [Arrows] Volt/Time | [D] AC/DC | [T] Trig 50%"
        sync_scope_status()
        return True
    except Exception:
        sock = None
        connected = False
        error_msg = f"Could not reach {ip} (Timeout / No response)"
        status_text = "No connection! Enter IP address and press ENTER, or ESC to quit."
        return False

def query_scope(cmd):
    global connected
    if not connected or not sock:
        raise ConnectionError("Not connected")
    sock.sendall((cmd + "\n").encode())
    return sock.recv(1024).decode().strip()

def send_command(cmd, message):
    global status_text, connected
    if not connected or not sock:
        return
    try:
        sock.sendall((cmd + "\n").encode())
        status_text = f"Sent: {message} ({cmd})"
    except Exception:
        connected = False
        status_text = "Lost connection to scope! Press [I] for IP or wait..."

def fetch_waveform():
    global connected
    if not connected or not sock:
        return b""
    sock.sendall(b":WAV:DATA?\n")
    data = b""
    while len(data) < 1212:
        chunk = sock.recv(2048)
        if not chunk:
            raise ConnectionError("Connection broken")
        data += chunk
    return data[11:1211]

def sync_scope_status():
    global current_time, current_volt, current_trig, ch1_offset, ch1_coupling, connected
    if not connected:
        return
    try:
        current_time = float(query_scope(":TIM:MAIN:SCAL?"))
        current_volt = float(query_scope(":CHAN1:SCAL?"))
        current_trig = float(query_scope(":TRIG:EDG:LEV?"))
        ch1_offset = float(query_scope(":CHAN1:OFFS?"))
        ch1_coupling = query_scope(":CHAN1:COUP?")
    except Exception:
        connected = False

def find_nearest_index(lst, value):
    return min(range(len(lst)), key=lambda i: abs(lst[i] - value))

def format_unit(value, unit):
    sign = "-" if value < 0 else ""
    v = abs(value)
    if v == 0:    return f"0 {unit}"
    if v < 1e-6:  return f"{sign}{v*1e9:.1f} n{unit}"
    if v < 1e-3:  return f"{sign}{v*1e6:.1f} u{unit}"
    if v < 1.0:   return f"{sign}{v*1e3:.1f} m{unit}"
    return f"{sign}{v:.2f} {unit}"

# --- PYGAME INITIALIZATION ---
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Rigol DS1054Z - Live Scope")
clock = pygame.time.Clock()
font = pygame.font.SysFont("consolas", 16)
small_font = pygame.font.SysFont("consolas", 13, bold=True)
hud_font = pygame.font.SysFont("consolas", 18, bold=True)
large_font = pygame.font.SysFont("consolas", 24, bold=True)

# Try connecting on startup; open IP selector if unreachable
if not connect_scope(rigol_ip):
    ip_input_active = True

frame_counter = 0
reconnect_counter = 0

# --- MAIN LOOP ---
running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        elif event.type == pygame.KEYDOWN:
            # --- MODE 1: IP INPUT POPUP ACTIVE ---
            if ip_input_active:
                if event.key == pygame.K_ESCAPE:
                    if connected:
                        ip_input_active = False
                    else:
                        running = False
                elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    rigol_ip = ip_buffer.strip()
                    save_ip(rigol_ip)
                    status_text = f"Connecting to {rigol_ip}..."
                    pygame.display.flip()
                    if connect_scope(rigol_ip):
                        ip_input_active = False
                elif event.key == pygame.K_BACKSPACE:
                    ip_buffer = ip_buffer[:-1]
                else:
                    if event.unicode in "0123456789." and len(ip_buffer) < 15:
                        ip_buffer += event.unicode

            # --- MODE 2: NORMAL OSCILLOSCOPE CONTROL ---
            else:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_i:
                    ip_input_active = True
                    ip_buffer = rigol_ip
                    error_msg = ""
                elif event.key == pygame.K_UP:
                    idx = find_nearest_index(VOLT_STEPS, current_volt)
                    if idx < len(VOLT_STEPS) - 1:
                        current_volt = VOLT_STEPS[idx + 1]
                        send_command(f":CHAN1:SCAL {current_volt}", f"CH1 {format_unit(current_volt, 'V/div')}")
                elif event.key == pygame.K_DOWN:
                    idx = find_nearest_index(VOLT_STEPS, current_volt)
                    if idx > 0:
                        current_volt = VOLT_STEPS[idx - 1]
                        send_command(f":CHAN1:SCAL {current_volt}", f"CH1 {format_unit(current_volt, 'V/div')}")
                elif event.key == pygame.K_RIGHT:
                    idx = find_nearest_index(TIMEBASE_STEPS, current_time)
                    if idx < len(TIMEBASE_STEPS) - 1:
                        current_time = TIMEBASE_STEPS[idx + 1]
                        send_command(f":TIM:MAIN:SCAL {current_time}", f"Timebase {format_unit(current_time, 's/div')}")
                elif event.key == pygame.K_LEFT:
                    idx = find_nearest_index(TIMEBASE_STEPS, current_time)
                    if idx > 0:
                        current_time = TIMEBASE_STEPS[idx - 1]
                        send_command(f":TIM:MAIN:SCAL {current_time}", f"Timebase {format_unit(current_time, 's/div')}")
                elif event.key == pygame.K_d:
                    cur_idx = COUPLING_MODES.index(ch1_coupling) if ch1_coupling in COUPLING_MODES else 0
                    ch1_coupling = COUPLING_MODES[(cur_idx + 1) % len(COUPLING_MODES)]
                    send_command(f":CHAN1:COUP {ch1_coupling}", f"CH1 Coupling: {ch1_coupling}")
                elif event.key in (pygame.K_PAGEUP, pygame.K_KP_PLUS):
                    current_trig = round(current_trig + (current_volt * 0.2), 5)
                    send_command(f":TRIG:EDG:LEV {current_trig}", f"Trigger {format_unit(current_trig, 'V')}")
                elif event.key in (pygame.K_PAGEDOWN, pygame.K_KP_MINUS):
                    current_trig = round(current_trig - (current_volt * 0.2), 5)
                    send_command(f":TRIG:EDG:LEV {current_trig}", f"Trigger {format_unit(current_trig, 'V')}")
                elif event.key == pygame.K_t:
                    if len(latest_waveform) > 0:
                        mid_byte = (min(latest_waveform) + max(latest_waveform)) / 2.0
                        divs_from_center = (mid_byte - 128.0) / 32.0
                        current_trig = round((divs_from_center * current_volt) - ch1_offset, 5)
                        send_command(f":TRIG:EDG:LEV {current_trig}", f"Trigger 50% ({format_unit(current_trig, 'V')})")
                elif event.key == pygame.K_SPACE:
                    is_running = not is_running
                    send_command(":RUN" if is_running else ":STOP", "RUN" if is_running else "STOP")
                elif event.key == pygame.K_a:
                    is_running = True
                    send_command(":AUT", "AUTO-scale")
                elif event.key == pygame.K_s:
                    is_running = True
                    send_command(":SING", "SINGLE Trigger")
                elif event.key == pygame.K_f:
                    send_command(":TFOR", "FORCE Trigger")
                elif event.key == pygame.K_c:
                    send_command(":CLE", "CLEAR")

    # Background sync & auto-reconnect
    if connected:
        frame_counter += 1
        if frame_counter >= 30:
            frame_counter = 0
            sync_scope_status()
    elif not ip_input_active:
        reconnect_counter += 1
        if reconnect_counter >= 90:
            reconnect_counter = 0
            connect_scope(rigol_ip)

    # --- RENDER SCREEN ---
    screen.fill((10, 15, 20))

    # Grid
    for x in range(0, WIDTH, 100):
        pygame.draw.line(screen, (30, 40, 50), (x, 0), (x, 600))
    for y in range(0, 601, 75):
        pygame.draw.line(screen, (30, 40, 50), (0, y), (WIDTH, y))

    # 0V Ground Reference Line
    zero_y = max(8, min(592, 300 - int((ch1_offset / current_volt) * 75)))
    for x in range(0, WIDTH, 16):
        pygame.draw.line(screen, (60, 65, 45), (x, zero_y), (x + 8, zero_y), 1)
    pygame.draw.polygon(screen, (255, 220, 0), [(0, zero_y - 7), (14, zero_y), (0, zero_y + 7)])
    screen.blit(small_font.render(f"0V ({ch1_coupling})", True, (255, 220, 0)), (18, zero_y - 8))

    # Trigger Level Line
    trig_y = max(5, min(595, 300 - int(((current_trig + ch1_offset) / current_volt) * 75)))
    pygame.draw.line(screen, (90, 50, 20), (0, trig_y), (WIDTH, trig_y), 1)
    pygame.draw.polygon(screen, (255, 140, 0), [(WIDTH, trig_y), (WIDTH - 14, trig_y - 7), (WIDTH - 14, trig_y + 7)])

    # Fetch & draw waveform (with anti-hang protection)
    if connected and not ip_input_active:
        try:
            bytes_data = fetch_waveform()
            if len(bytes_data) > 0:
                latest_waveform = bytes_data
        except Exception:
            connected = False
            status_text = f"Lost connection to {rigol_ip}! Reconnecting... (Press [I] to change IP)"

    if len(latest_waveform) > 1:
        points = [(x, 600 - int((v / 255.0) * 600)) for x, v in enumerate(latest_waveform)]
        trace_color = (255, 220, 0) if connected else (120, 110, 60)
        pygame.draw.lines(screen, trace_color, False, points, 2)

    # Top-left HUD
    coup_color = (100, 255, 140) if ch1_coupling == "DC" else (100, 220, 255) if ch1_coupling == "AC" else (255, 100, 100)
    screen.blit(hud_font.render(f"CH1: {format_unit(current_volt, 'V/div')}", True, (255, 220, 0)), (15, 12))
    screen.blit(hud_font.render(f"[{ch1_coupling}]", True, coup_color), (195, 12))
    screen.blit(hud_font.render(f"TIME: {format_unit(current_time, 's/div')}", True, (200, 210, 220)), (265, 12))
    screen.blit(hud_font.render(f"TRIG: {format_unit(current_trig, 'V')}", True, (255, 140, 0)), (465, 12))

    # Top-right IP & connection status
    ip_color = (100, 255, 140) if connected else (255, 90, 90)
    ip_status = f"IP: {rigol_ip} {'[ONLINE]' if connected else '[OFFLINE]'}"
    screen.blit(font.render(ip_status, True, ip_color), (WIDTH - 260, 14))

    # --- IP SELECTOR POPUP ---
    if ip_input_active:
        box_w, box_h = 520, 170
        box_x, box_y = (WIDTH - box_w) // 2, (HEIGHT - box_h) // 2
        pygame.draw.rect(screen, (20, 28, 38), (box_x, box_y, box_w, box_h))
        pygame.draw.rect(screen, (100, 180, 255), (box_x, box_y, box_w, box_h), 2)

        screen.blit(large_font.render("Enter Rigol DS1054Z IP Address:", True, (255, 255, 255)), (box_x + 25, box_y + 20))

        pygame.draw.rect(screen, (10, 15, 20), (box_x + 25, box_y + 62, box_w - 50, 42))
        pygame.draw.rect(screen, (255, 220, 0), (box_x + 25, box_y + 62, box_w - 50, 42), 2)
        screen.blit(large_font.render(ip_buffer + "_", True, (255, 220, 0)), (box_x + 38, box_y + 70))

        if error_msg:
            screen.blit(font.render(error_msg, True, (255, 100, 100)), (box_x + 25, box_y + 115))
        else:
            screen.blit(font.render("Press [ENTER] to connect & save | [ESC] Cancel", True, (170, 190, 210)), (box_x + 25, box_y + 115))

    # Bottom status bar
    pygame.draw.rect(screen, (25, 30, 40), (0, 600, WIDTH, 30))
    screen.blit(font.render(status_text, True, (180, 220, 255)), (10, 607))

    pygame.display.flip()
    clock.tick(60)

# --- CLEANUP ---
if sock:
    try:
        sock.close()
    except Exception:
        pass
pygame.quit()
