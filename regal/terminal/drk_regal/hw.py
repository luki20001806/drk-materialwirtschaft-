"""Lampen, Summer und Taster auf dem Terminal-Board. Fehlt das Board, läuft alles ohne."""
import logging
import time

log = logging.getLogger('hw')
RED, YELLOW, GREEN, BUZZER, BUTTON = 17, 27, 22, 18, 23


class Hw:
    def __init__(self, on_button):
        self.ok = False
        try:
            from gpiozero import LED, Button, Buzzer
            self.r, self.y, self.g, self.b = LED(RED), LED(YELLOW), LED(GREEN), Buzzer(BUZZER)
            self.btn = Button(BUTTON, pull_up=True, bounce_time=.05)
            self.btn.when_pressed = on_button
            self.ok = True
        except Exception as e:
            log.warning('Terminal-Board nicht gefunden: %s', e)

    def lamp(self, color):
        if self.ok:
            for n, l in (('r', self.r), ('y', self.y), ('g', self.g)):
                l.value = n == color

    def beep(self, n=1, on=.06):
        if self.ok:
            self.b.beep(on_time=on, off_time=.08, n=n, background=True)
