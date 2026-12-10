"""Poll SDL gamepads and raw joysticks on the Tk main thread."""
import os
import re
import threading
import time

os.environ.setdefault('SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS', '1')
import pygame
from pygame._sdl2 import controller


# Retain learned button numbers across mode changes for this app session.
PADDLES_BY_GUID = {}


class RawMapping:
    """Read explicit SDL-style bindings without initializing SDL GameController."""

    def __init__(self, mapping):
        guid, _, *fields = mapping.split(',')
        if not re.fullmatch(r'[0-9a-fA-F]{32}', guid):
            raise ValueError('Gamepad mapping must start with a 32-digit GUID.')
        self.guid = guid.lower()
        self.bindings = {}
        for field in fields:
            name, _, source = field.partition(':')
            if name in ('', 'platform', 'crc', 'hint', 'sdk>=', 'sdk<='):
                continue
            match = re.fullmatch(r'([+-]?)([abh])(\d+)(?:\.(1|2|4|8))?(~?)', source)
            if not match:
                raise ValueError(f'Unsupported gamepad binding: {field}')
            half, kind, index, hat, inverted = match.groups()
            if (kind == 'h') != bool(hat) or (kind != 'a' and (half or inverted)):
                raise ValueError(f'Unsupported gamepad binding: {field}')
            self.bindings[name] = (kind, int(index), int(hat or 0), half, bool(inverted))
        for name, kind in (('leftx', 'a'), ('lefty', 'a'), ('b', 'b')):
            source = self.bindings.get(name)
            if source is None or source[0] != kind or source[3]:
                raise ValueError('Gamepad mapping requires full left-stick axes and a raw B button.')

    def validate(self, raw):
        counts = {'a': raw.get_numaxes(), 'b': raw.get_numbuttons(), 'h': raw.get_numhats()}
        for name, (kind, index, _, _, _) in self.bindings.items():
            if index >= counts[kind]:
                raise ValueError(f'{name} binding {kind}{index} is unavailable on this joystick.')

    def read(self, raw, name, *, trigger=False):
        if name not in self.bindings:
            return 0
        kind, index, mask, half, inverted = self.bindings[name]
        if kind == 'b':
            return raw.get_button(index)
        if kind == 'h':
            x, y = raw.get_hat(index)
            return {1: y > 0, 2: x > 0, 4: y < 0, 8: x < 0}[mask]
        value = raw.get_axis(index)
        if inverted:
            value = -value
        if half:
            return max(0, value if half == '+' else -value)
        return (value + 1) / 2 if trigger else value


class XboxInput:
    def __init__(self, mapping=None):
        self.mapping = RawMapping(mapping) if mapping else None
        self.axes = {}
        self.held = set()
        self.pad = None
        self.raw = None
        self.devices = {}
        self.raw_count = 0
        self.raw_held = set()
        self.learning = None
        self.notice = ''
        self.deadline = 0
        self.init_errors = []
        self.scan_errors = []
        self.poll_error = ''
        self.last_count = None

        if threading.current_thread() is not threading.main_thread():
            self.init_errors.append('Pygame must be initialized on the main thread.')
            return
        # Tk owns the native window. SDL needs a video backend for its event queue.
        use_dummy = 'SDL_VIDEODRIVER' not in os.environ
        if use_dummy:
            os.environ['SDL_VIDEODRIVER'] = 'dummy'
        try:
            modules = [('SDL event queue', pygame.display), ('Raw joystick', pygame.joystick)]
            if self.mapping is None:
                modules.append(('SDL GameController', controller))
            for name, module in modules:
                try:
                    module.init()
                except (RuntimeError, pygame.error) as error:
                    self.init_errors.append(f'{name}: {error}')
        finally:
            if use_dummy:
                os.environ.pop('SDL_VIDEODRIVER', None)

    def scan(self, count):
        self.scan_errors.clear()
        devices = {}
        try:
            for index in range(count):
                try:
                    raw = pygame.joystick.Joystick(index)
                    instance = raw.get_instance_id()
                except pygame.error as error:
                    self.scan_errors.append(f'Opening joystick {index}: {error}')
                    continue
                if self.mapping is not None and raw.get_guid() == self.mapping.guid:
                    try:
                        self.mapping.validate(raw)
                    except ValueError as error:
                        self.scan_errors.append(str(error))
                    else:
                        if self.raw is None:
                            self.raw = raw
                mapped = self.mapping is None and controller.get_init() and controller.is_controller(index)
                devices[instance] = (raw, mapped)
                if mapped and self.pad is None:
                    try:
                        self.pad = controller.Controller(index)
                        self.raw = raw
                    except pygame.error as error:
                        self.scan_errors.append(f'Opening GameController {index}: {error}')
        finally:
            for instance in self.devices.keys() - devices.keys():
                self.devices[instance][0].quit()
            self.devices = devices

    def reset_pad(self):
        if self.pad is not None:
            self.pad.quit()
        self.pad = None
        self.raw = None
        self.raw_held.clear()
        self.learning = None
        self.notice = ''

    def diagnostics(self):
        sdl = '.'.join(map(str, pygame.get_sdl_version()))
        lines = [f'Pygame {pygame.version.ver}   SDL {sdl}',
                 f'Detected joysticks: {self.raw_count}   '
                 f'SDL GameControllers: {sum(mapped for _, mapped in self.devices.values())}']
        if self.mapping is not None:
            lines.append(f'Custom mapping GUID: {self.mapping.guid}')
        lines.extend(f'Error: {error}' for error in self.init_errors + self.scan_errors)
        if self.poll_error:
            lines.append(f'Error: {self.poll_error}')
        for raw, mapped in self.devices.values():
            try:
                active = ' • active' if raw is self.raw else ''
                status = 'SDL GameController' if mapped else 'Raw joystick • no SDL mapping'
                if self.mapping is not None and raw is self.raw:
                    status = 'Raw joystick • custom mapping'
                lines.extend(('', f'{raw.get_name()} ({status}{active})',
                              f'GUID: {raw.get_guid()}'))
                axes, buttons, hats = raw.get_numaxes(), raw.get_numbuttons(), raw.get_numhats()
                lines.append(f'Axes: {axes}   Buttons: {buttons}   Hats: {hats}')
                lines.append('Axes: ' + '  '.join(f'{i}={raw.get_axis(i):+.3f}' for i in range(axes)))
                lines.append('Buttons: ' + '  '.join(f'{i}={raw.get_button(i)}' for i in range(buttons)))
                lines.append('Hats: ' + '  '.join(f'{i}={raw.get_hat(i)}' for i in range(hats)))
            except pygame.error as error:
                lines.append(f'Error reading joystick: {error}')
        return '\n'.join(lines)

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
        try:
            return self.read_input()
        except pygame.error as error:
            self.poll_error = f'Polling gamepad: {error}'
            self.last_count = None
            self.reset_pad()
            self.axes.clear()
            self.held.clear()
            return b'', 'Gamepad input error'

    def read_input(self):
        if not (pygame.display.get_init() and pygame.joystick.get_init()):
            return b'', 'Gamepad initialization failed'
        # get() pumps SDL and drains the queue, even in the absence of a device.
        events = pygame.event.get()
        topology_changed = any(event.type in (pygame.JOYDEVICEADDED, pygame.JOYDEVICEREMOVED,
                                              pygame.CONTROLLERDEVICEREMAPPED)
                               for event in events)
        self.raw_count = pygame.joystick.get_count()
        detached = self.pad is not None and not self.pad.attached()
        if self.mapping is not None and self.raw is not None:
            instance = self.raw.get_instance_id()
            detached = any(event.type == pygame.JOYDEVICEREMOVED and event.instance_id == instance
                           for event in events)
            if not detached and (topology_changed or self.raw_count != self.last_count):
                detached = all(pygame.joystick.Joystick(index).get_instance_id() != instance
                               for index in range(self.raw_count))
        if detached:
            self.reset_pad()
        if topology_changed or detached or self.raw_count != self.last_count:
            self.scan(self.raw_count)
            self.last_count = self.raw_count
        self.poll_error = ''
        if detached or self.raw is None:
            self.axes.clear()
            self.held.clear()
            if self.mapping is not None:
                return b'', 'Waiting for the custom-mapped gamepad'
            if self.raw_count and not any(mapped for _, mapped in self.devices.values()):
                return b'', 'Joystick detected. See Gamepad diagnostics for SDL mapping status.'
            return b'', 'Waiting for a mapped gamepad'
        if self.mapping is None:
            self.read_mapped_input()
        else:
            self.read_custom_input()
        return self.packet()

    def read_mapped_input(self):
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

    def read_custom_input(self):
        self.axes = {
            axis: self.mapping.read(self.raw, source, trigger=axis.startswith('TRIGGER'))
            for axis, source in (('LEFTX', 'leftx'), ('LEFTY', 'lefty'),
                                 ('RIGHTX', 'rightx'), ('RIGHTY', 'righty'),
                                 ('TRIGGERLEFT', 'lefttrigger'), ('TRIGGERRIGHT', 'righttrigger'))
        }
        self.held = {
            label for label, source in (
                ('A', 'a'), ('B', 'b'), ('X', 'x'), ('Y', 'y'),
                ('LEFTSHOULDER', 'leftshoulder'), ('RIGHTSHOULDER', 'rightshoulder'),
                ('LEFTSTICK', 'leftstick'), ('RIGHTSTICK', 'rightstick'),
                ('DPAD_UP', 'dpup'), ('DPAD_DOWN', 'dpdown'),
                ('DPAD_LEFT', 'dpleft'), ('DPAD_RIGHT', 'dpright'),
                ('L4', 'paddle2'), ('R4', 'paddle1'))
            if self.mapping.read(self.raw, source) > 0.5
        }

    def packet(self):
        self.read_paddles()
        x = round(100 * self.axes['LEFTX'])
        y = round(-100 * self.axes['LEFTY'])
        # A stop replaces the stick token. Even with four buttons the packet is 17 bytes.
        motion = 'space' if 'B' in self.held else f'j{x + 100:02x}{y + 100:02x}'
        tokens = [motion] + ['x' + k for k in 'abxy' if k.upper() in self.held]
        label = 'Xbox stop' if 'B' in self.held else f'Xbox steer {x}   drive {y}'
        return ','.join(tokens).encode('ascii'), label

    def close(self):
        self.reset_pad()
        for raw, _ in self.devices.values():
            raw.quit()
        self.devices.clear()
        if self.mapping is None and controller.get_init():
            controller.quit()
        if pygame.joystick.get_init():
            pygame.joystick.quit()
        if pygame.display.get_init():
            pygame.display.quit()
