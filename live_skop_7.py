# --- tredje försöket till att rita upp vågform från Rigol 1054z på skärmen ---
# --- FUNKAR! Tack till Gemini AI ---

import socket
import pygame

# --- KONFIGURATION ---
RIGOL_IP = "192.168.10.130"
PORT = 5555
BREDD, HOJD = 1200, 630

TIDBAS_STEG = [
    5e-9, 10e-9, 20e-9, 50e-9, 100e-9, 200e-9, 500e-9,
    1e-6, 2e-6, 5e-6, 10e-6, 20e-6, 50e-6, 100e-6, 200e-6, 500e-6,
    1e-3, 2e-3, 5e-3, 10e-3, 20e-3, 50e-3, 100e-3, 200e-3, 500e-3,
    1.0, 2.0, 5.0, 10.0, 20.0, 50.0
]

VOLT_STEG = [
    0.001, 0.002, 0.005, 0.01, 0.02, 0.05,
    0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0
]

KOPPLING_LAGEN = ["DC", "AC", "GND"]

# --- 1. KOPPLA UPP MOT HÅRDVARAN ---
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.settimeout(2.0)
s.connect((RIGOL_IP, PORT))

s.sendall(b":WAV:SOUR CHAN1\n")
s.sendall(b":WAV:MODE NORM\n")
s.sendall(b":WAV:FORM BYTE\n")

# --- 2. HJÄLPFUNKTIONER FÖR HÅRDVARAN ---
def fraga_skop(cmd):
    s.sendall((cmd + "\n").encode())
    return s.recv(1024).decode().strip()

def skicka_kommando(cmd, meddelande):
    global status_text
    s.sendall((cmd + "\n").encode())
    status_text = f"Skickat: {meddelande} ({cmd})"

def hitta_narmaste_index(lista, varde):
    return min(range(len(lista)), key=lambda i: abs(lista[i] - varde))

def formatera_enhet(varde, enhet):
    tecken = "-" if varde < 0 else ""
    v = abs(varde)
    if v == 0:    return f"0 {enhet}"
    if v < 1e-6:  return f"{tecken}{v*1e9:.1f} n{enhet}"
    if v < 1e-3:  return f"{tecken}{v*1e6:.1f} u{enhet}"
    if v < 1.0:   return f"{tecken}{v*1e3:.1f} m{enhet}"
    return f"{tecken}{v:.2f} {enhet}"

def hamta_vagform():
    s.sendall(b":WAV:DATA?\n")
    data = b""
    while len(data) < 1212:
        chunk = s.recv(2048)
        if not chunk:
            break
        data += chunk
    return data[11:1211]

def synka_skop_status():
    global nuvarande_tid, nuvarande_volt, nuvarande_trig, ch1_offset, ch1_koppling
    try:
        nuvarande_tid = float(fraga_skop(":TIM:MAIN:SCAL?"))
        nuvarande_volt = float(fraga_skop(":CHAN1:SCAL?"))
        nuvarande_trig = float(fraga_skop(":TRIG:EDG:LEV?"))
        ch1_offset = float(fraga_skop(":CHAN1:OFFS?"))
        ch1_koppling = fraga_skop(":CHAN1:COUP?")
    except Exception:
        pass

# Läs in startvärden från skopet
nuvarande_tid = 1e-3
nuvarande_volt = 1.0
nuvarande_trig = 0.0
ch1_offset = 0.0
ch1_koppling = "DC"
senaste_vagform = b""
synka_skop_status()

# --- 3. INITIERING AV SKÄRMBUFFERT ---
pygame.init()
skarm = pygame.display.set_mode((BREDD, HOJD))
pygame.display.set_caption("Rigol DS1054Z - Live Rådata, AC/DC & Auto-Trigger")
klocka = pygame.time.Clock()
font = pygame.font.SysFont("consolas", 16)
liten_font = pygame.font.SysFont("consolas", 13, bold=True)
hud_font = pygame.font.SysFont("consolas", 18, bold=True)

status_text = "[Pilar] Volt/Tid | [D] AC/DC/GND | [PgUp/PgDn] Trigger | [T] Centrera Trig (50%) | [SPACE] Run/Stop"
ar_igang = True
frame_raknare = 0

# --- 4. HUVUDLOOP ---
kor = True
while kor:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            kor = False
            
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                kor = False
                
            # --- VOLT/DIV (Upp / Ner) ---
            elif event.key == pygame.K_UP:
                idx = hitta_narmaste_index(VOLT_STEG, nuvarande_volt)
                if idx < len(VOLT_STEG) - 1:
                    nuvarande_volt = VOLT_STEG[idx + 1]
                    skicka_kommando(f":CHAN1:SCAL {nuvarande_volt}", f"CH1 {formatera_enhet(nuvarande_volt, 'V/div')}")
                    
            elif event.key == pygame.K_DOWN:
                idx = hitta_narmaste_index(VOLT_STEG, nuvarande_volt)
                if idx > 0:
                    nuvarande_volt = VOLT_STEG[idx - 1]
                    skicka_kommando(f":CHAN1:SCAL {nuvarande_volt}", f"CH1 {formatera_enhet(nuvarande_volt, 'V/div')}")

            # --- TIDBAS (Vänster / Höger) ---
            elif event.key == pygame.K_RIGHT:
                idx = hitta_narmaste_index(TIDBAS_STEG, nuvarande_tid)
                if idx < len(TIDBAS_STEG) - 1:
                    nuvarande_tid = TIDBAS_STEG[idx + 1]
                    skicka_kommando(f":TIM:MAIN:SCAL {nuvarande_tid}", f"Tidbas {formatera_enhet(nuvarande_tid, 's/div')}")

            elif event.key == pygame.K_LEFT:
                idx = hitta_narmaste_index(TIDBAS_STEG, nuvarande_tid)
                if idx > 0:
                    nuvarande_tid = TIDBAS_STEG[idx - 1]
                    skicka_kommando(f":TIM:MAIN:SCAL {nuvarande_tid}", f"Tidbas {formatera_enhet(nuvarande_tid, 's/div')}")

            # --- D: Växla AC / DC / GND koppling ---
            elif event.key == pygame.K_d:
                nu_idx = KOPPLING_LAGEN.index(ch1_koppling) if ch1_koppling in KOPPLING_LAGEN else 0
                ch1_koppling = KOPPLING_LAGEN[(nu_idx + 1) % len(KOPPLING_LAGEN)]
                skicka_kommando(f":CHAN1:COUP {ch1_koppling}", f"CH1 Koppling: {ch1_koppling}")

            # --- TRIGGER-NIVÅ (Page Up / Page Down eller Numpad +/-) ---
            elif event.key in (pygame.K_PAGEUP, pygame.K_KP_PLUS):
                steg = nuvarande_volt * 0.2
                nuvarande_trig = round(nuvarande_trig + steg, 5)
                skicka_kommando(f":TRIG:EDG:LEV {nuvarande_trig}", f"Trigger {formatera_enhet(nuvarande_trig, 'V')}")

            elif event.key in (pygame.K_PAGEDOWN, pygame.K_KP_MINUS):
                steg = nuvarande_volt * 0.2
                nuvarande_trig = round(nuvarande_trig - steg, 5)
                skicka_kommando(f":TRIG:EDG:LEV {nuvarande_trig}", f"Trigger {formatera_enhet(nuvarande_trig, 'V')}")

            # --- T: Centrera Trigger exakt i mitten (50%) av vågformen oavsett AC/DC ---
            elif event.key == pygame.K_t:
                if len(senaste_vagform) > 0:
                    # Hitta mittpunkten mellan topp och botten i rådatan (0-255)
                    mitt_byte = (min(senaste_vagform) + max(senaste_vagform)) / 2.0
                    # Rigol DS1054Z har 8 vertikala rutor och 256 steg (32 steg per ruta, 128 = skärmens mitt)
                    rutor_fran_mitt = (mitt_byte - 128.0) / 32.0
                    # Räkna om till verklig spänning (kompenserat för kanalens vertikala offset)
                    nuvarande_trig = round((rutor_fran_mitt * nuvarande_volt) - ch1_offset, 5)
                    skicka_kommando(f":TRIG:EDG:LEV {nuvarande_trig}", f"Trigger 50% ({formatera_enhet(nuvarande_trig, 'V')})")
                else:
                    nuvarande_trig = 0.0
                    skicka_kommando(":TRIG:EDG:LEV 0", "Trigger nollställd (0V)")

            # --- ÖVRIGA TANGENTER ---
            elif event.key == pygame.K_SPACE:
                ar_igang = not ar_igang
                skicka_kommando(":RUN" if ar_igang else ":STOP", "RUN" if ar_igang else "STOP")
            elif event.key == pygame.K_a:
                ar_igang = True
                skicka_kommando(":AUT", "AUTO-skala")
            elif event.key == pygame.K_s:
                ar_igang = True
                skicka_kommando(":SING", "SINGLE Trigger")
            elif event.key == pygame.K_f:
                skicka_kommando(":TFOR", "FORCE Trigger")
            elif event.key == pygame.K_c:
                skicka_kommando(":CLE", "CLEAR")

    # Synka värdena från skopet var 30:e bildruta
    frame_raknare += 1
    if frame_raknare >= 30:
        frame_raknare = 0
        synka_skop_status()

    # Rensa skärmen
    skarm.fill((10, 15, 20))

    # Rita rutnätet (12x8 rutor, varje ruta är 75 px hög)
    for x in range(0, BREDD, 100):
        pygame.draw.line(skarm, (30, 40, 50), (x, 0), (x, 600))
    for y in range(0, 601, 75):
        pygame.draw.line(skarm, (30, 40, 50), (0, y), (BREDD, y))

    # --- RITA 0V-NOLLREFERENSEN (Vänsterkant + streckad linje) ---
    noll_y = 300 - int((ch1_offset / nuvarande_volt) * 75)
    noll_y = max(8, min(592, noll_y))
    
    for x in range(0, BREDD, 16):
        pygame.draw.line(skarm, (60, 65, 45), (x, noll_y), (x + 8, noll_y), 1)
    pygame.draw.polygon(skarm, (255, 220, 0), [(0, noll_y - 7), (14, noll_y), (0, noll_y + 7)])
    noll_etikett = liten_font.render(f"0V ({ch1_koppling})", True, (255, 220, 0))
    skarm.blit(noll_etikett, (18, noll_y - 8))

    # --- RITA TRIGGER-NIVÅN (Högerkant) ---
    trig_y = 300 - int(((nuvarande_trig + ch1_offset) / nuvarande_volt) * 75)
    trig_y = max(5, min(595, trig_y))
    pygame.draw.line(skarm, (90, 50, 20), (0, trig_y), (BREDD, trig_y), 1)
    pygame.draw.polygon(skarm, (255, 140, 0), [(BREDD, trig_y), (BREDD - 14, trig_y - 7), (BREDD - 14, trig_y + 7)])

    # --- HÄMTA OCH RITA VÅGFORMEN ---
    try:
        bytes_data = hamta_vagform()
        if len(bytes_data) > 0:
            senaste_vagform = bytes_data
        punkter = []
        for x, varde in enumerate(bytes_data):
            y = 600 - int((varde / 255.0) * 600)
            punkter.append((x, y))

        if len(punkter) > 1:
            pygame.draw.lines(skarm, (255, 220, 0), False, punkter, 2)
    except Exception:
        pass

    # --- RITA HUD UPPE TILL VÄNSTER ---
    kopp_farg = (100, 255, 140) if ch1_koppling == "DC" else (100, 220, 255) if ch1_koppling == "AC" else (255, 100, 100)
    
    hud_volt = hud_font.render(f"CH1: {formatera_enhet(nuvarande_volt, 'V/div')}", True, (255, 220, 0))
    hud_kopp = hud_font.render(f"[{ch1_koppling}]", True, kopp_farg)
    hud_tid  = hud_font.render(f"TID: {formatera_enhet(nuvarande_tid, 's/div')}", True, (200, 210, 220))
    hud_trig = hud_font.render(f"TRIG: {formatera_enhet(nuvarande_trig, 'V')}", True, (255, 140, 0))
    
    skarm.blit(hud_volt, (15, 12))
    skarm.blit(hud_kopp, (195, 12))
    skarm.blit(hud_tid,  (265, 12))
    skarm.blit(hud_trig, (465, 12))

    # --- RITA STATUSRADEN LÄNGST NER ---
    pygame.draw.rect(skarm, (25, 30, 40), (0, 600, BREDD, 30))
    text_yta = font.render(status_text, True, (180, 220, 255))
    skarm.blit(text_yta, (10, 607))

    pygame.display.flip()
    klocka.tick(60)

# --- STÄDA UPP ---
s.close()
pygame.quit()