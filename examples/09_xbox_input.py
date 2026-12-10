"""Echo Xbox face buttons received over BLE. All four channels are motor-free."""
import time
from wellington_xrp import WirelessKeyboard


def main():
    keyboard = WirelessKeyboard(name='Wellington-XRP-Xbox')
    last_sample = None
    while True:
        keyboard.update()
        now = time.ticks_ms()
        if not keyboard.is_connected():
            last_sample = None
        elif last_sample is None or time.ticks_diff(now, last_sample) >= 200:
            # The laptop sends xa, xb, xx, and xy while those buttons are held.
            keyboard.send_data({'xbox_' + button: int(keyboard.is_pressed('x' + button))
                                for button in 'abxy'})
            last_sample = now
        time.sleep_ms(20)


if __name__ == '__main__':
    main()
