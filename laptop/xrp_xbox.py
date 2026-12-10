"""Read the four Xbox face buttons on the Tk main thread."""
import os
import time

os.environ.setdefault('SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS', '1')
import pygame
from pygame._sdl2 import controller


# Retain learned button numbers across mode changes for this app session.
PADDLES_BY_GUID = {}


class XboxInput:
    def __init__(self):
        self.axes = {}
        self.held = set()
        pygame.display.init()
        controller.init()
        self.pad = None
        self.raw = None
        self.raw_held = set()
        self.learning = None
        self.notice = ''
        self.deadline = 0

    def learn_paddle(self, label):
        if self.raw is not None:
            self.learning = label
            self.notice = f'Press and hold only {label} now.'
            self.deadline = time.monotonic() + 7

    def read_paddles(self):
        now = time.monotonic()
        pressed = {i for i in range(self.raw.get_numbuttons()) if self.raw.get_button(i)}
        new = pressed - self.raw_held
        self.raw_held = pressed
        mapping = PADDLES_BY_GUID.setdefault(self.raw.get_guid(), {})
        if self.learning:
            if now >= self.deadline:
                self.notice = f'No distinct button detected for {self.learning}.'
            elif len(new) == 1 and len(pressed) == 1:
                index = next(iter(new))
                shared = self.held - {'L4', 'R4'}
                if shared:
                    self.notice = f'{self.learning} reports as {", ".join(sorted(shared))}.'
                elif index in [value for key, value in mapping.items() if key != self.learning]:
                    self.notice = 'Both paddles report the same raw button.'
                else:
                    mapping[self.learning] = index
                    self.notice = f'{self.learning} learned as button {index}.'
            else:
                return
            self.learning = None
            self.deadline = now + 5
        elif now >= self.deadline:
            self.notice = ''
        self.held.update(label for label, index in mapping.items() if index in pressed)

    def poll(self):
        pygame.event.pump()
        pygame.event.clear()
        if self.pad is not None and not self.pad.attached():
            self.raw = None
            self.raw_held.clear()
            self.learning = None
            self.notice = ''
            self.pad.quit()
            self.pad = None
        if self.pad is None:
            for index in range(controller.get_count()):
                if controller.is_controller(index):
                    self.pad = controller.Controller(index)
                    self.raw = self.pad.as_joystick()
                    break
        if self.pad is None:
            self.axes.clear()
            self.held.clear()
            return b'', 'Waiting for Xbox controller'
        self.axes = {
            axis: self.pad.get_axis(getattr(pygame, 'CONTROLLER_AXIS_' + axis)) / 32768
            for axis in ('LEFTX', 'LEFTY', 'RIGHTX', 'RIGHTY', 'TRIGGERLEFT', 'TRIGGERRIGHT')
        }
        self.held = {
            button for button in ('A', 'B', 'X', 'Y', 'LEFTSHOULDER', 'RIGHTSHOULDER',
                                  'LEFTSTICK', 'RIGHTSTICK', 'DPAD_UP', 'DPAD_DOWN',
                                  'DPAD_LEFT', 'DPAD_RIGHT')
            if self.pad.get_button(getattr(pygame, 'CONTROLLER_BUTTON_' + button))
        }
        # SDL2 paddle IDs are stable even on pygame builds without named constants.
        for label, button in (('L4', getattr(pygame, 'CONTROLLER_BUTTON_PADDLE2', 17)),
                              ('R4', getattr(pygame, 'CONTROLLER_BUTTON_PADDLE1', 16))):
            if self.pad.get_button(button):
                self.held.add(label)
        self.read_paddles()
        x = round(100 * self.axes['LEFTX'])
        y = round(-100 * self.axes['LEFTY'])
        # A stop replaces the stick token. Even with four buttons the packet is 17 bytes.
        motion = 'space' if 'B' in self.held else f'j{x + 100:02x}{y + 100:02x}'
        tokens = [motion] + ['x' + k for k in 'abxy' if k.upper() in self.held]
        label = 'Xbox stop' if 'B' in self.held else f'Xbox steer {x}   drive {y}'
        return ','.join(tokens).encode('ascii'), label

    def close(self):
        controller.quit()
        pygame.display.quit()
