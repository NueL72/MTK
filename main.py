import serial
import serial.tools.list_ports
import time
import os
import subprocess
import struct

# --- DATABASE ---
CHIPSETS = {
    "0253": "MT6735", "0321": "MT6737", "0335": "MT6739",
    "0717": "MT6765 (Helio P35)", "0766": "MT6768 (Helio G80/G85)",
    "0788": "MT6771 (Helio P60)", "0811": "MT6779 (Helio P90)",
    "0953": "MT6785 (Helio G90)", "0813": "MT6833 (Dimensity 700)"
}

STORAGE_VENDORS = {
    0x02: "Toshiba/Kioxia", 0x11: "Toshiba", 0x13: "Micron",
    0x15: "Samsung", 0x45: "SanDisk", 0x70: "Kingston",
    0x90: "SK Hynix", 0xFE: "Micron"
}

def prepare_system():
    print("[*] Automatically clearing driver conflicts...")
    for cmd in [["systemctl", "stop", "ModemManager"], ["modprobe", "-r", "option"], ["modprobe", "-r", "cdc_acm"]]:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def handshake(ser):
    ser.timeout = 0
    start = time.time()
    while time.time() - start < 10:
        ser.write(b'\xa0')
        if b'\x5f' in ser.read(32):
            ser.write(b'\x0a\x50\x05')
            time.sleep(0.1)
            return True
    return False

def get_phone_info(ser):
    # 1. Disable Watchdog to keep connection alive
    ser.write(b'\xd4\x10\x00\x70\x00\x00\x00\x00\x01\x22\x00\x00\x00')
    ser.read(2) 

    # 2. Get HW Code (Chipset ID)
    ser.write(b'\xbb')
    hw_code = ser.read(2).hex().upper()
    chip_name = CHIPSETS.get(hw_code, "Unknown MediaTek")

    # 3. Get Target Config (Secure Boot & Storage Type)
    ser.write(b'\xd8')
    config = ser.read(4)

    # 4. Get Storage CID (Manufacturer Info)
    ser.write(b'\xee')
    cid = ser.read(16)

    print("\n" + "═"*45)
    print("           MTK DEVICE IDENTIFICATION")
    print("═"*45)
    
    # Manufacturer Logic
    vendor = "Unknown"
    if cid and len(cid) >= 1:
        vendor = STORAGE_VENDORS.get(cid[0], f"Generic (ID: {hex(cid[0])})")
    print(f" ▸ MANUFACTURER  : {vendor}")

    # Chipset Logic
    print(f" ▸ CHIPSET ID    : MT{hw_code} ({chip_name})")

    # Security Logic
    if config:
        sbc = "YES (Locked)" if (config[0] & 1) else "NO (Unlocked)"
        print(f" ▸ SECURE BOOT   : {sbc}")

        # Storage Type Logic
        stype = "UFS" if (config[2] & 0x10) else "eMMC"
        print(f" ▸ STORAGE TYPE  : {stype}")
    
    print("═"*45 + "\n")

def main():
    prepare_system()
    print("[*] Waiting for BROM Device... (Hold Vol buttons + Plug USB)")
    while True:
        ports = serial.tools.list_ports.comports()
        target = next((p.device for p in ports if "0E8D" in p.hwid.upper()), None)
        if target:
            try:
                with serial.Serial(target, 115200, timeout=1) as ser:
                    if handshake(ser):
                        print("[SUCCESS] Connected!")
                        get_phone_info(ser)
                        return 
            except: continue
        time.sleep(0.01)

if __name__ == "__main__":
    if os.geteuid() != 0:
        print("[!] Error: Run with 'sudo'")
    else:
        main()