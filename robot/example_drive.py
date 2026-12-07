"""Save to XRP as main.py only after testing manually with wheels raised."""
import time
from XRPLib.differential_drive import DifferentialDrive
from wireless_keyboard_backup import WirelessKeyboard

keyboard = WirelessKeyboard(name='Wellington-XRP-01')
drive = DifferentialDrive.get_default_differential_drive()
drive.set_effort(0, 0)

try:
    while True:
        keyboard.update()
        forward = 0
        turn = 0
        if keyboard.is_pressed('w'):
            forward += 0.3
        if keyboard.is_pressed('s'):
            forward -= 0.3
        if keyboard.is_pressed('a'):
            turn += 0.25
        if keyboard.is_pressed('d'):
            turn -= 0.25
        if keyboard.is_pressed('space'):
            forward = turn = 0
        if not keyboard.is_connected():
            forward = turn = 0
        drive.arcade(forward, turn)
        time.sleep_ms(20)
finally:
    drive.set_effort(0, 0)
