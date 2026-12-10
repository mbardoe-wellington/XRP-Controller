"""Press Enter to send a message. Watch the driver station console."""
import time

from wellington_xrp import WirelessKeyboard

ROBOT_NAME = 'Wellington-XRP-Text'


def main():
    keyboard = WirelessKeyboard(name=ROBOT_NAME)
    last_notice = None
    while True:
        keyboard.update()
        if keyboard.is_connected():
            now = time.ticks_ms()
            if keyboard.just_pressed('enter'):
                keyboard.send_telemetry('The XRP received Enter.')
            # Use ticks_diff so the reminder still works after the clock wraps.
            if last_notice is None or time.ticks_diff(now, last_notice) >= 2000:
                if keyboard.send_telemetry('XRP ready. Press Enter to send a message.'):
                    last_notice = now
        else:
            last_notice = None
        time.sleep_ms(20)


if __name__ == '__main__':
    main()

