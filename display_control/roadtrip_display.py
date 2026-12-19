#!/usr/bin/env python3
"""
Road trip: a retro café racer riding along a lake below the mountains, with the clock on top.

- slow parallax: far mountains, cypresses and lake glints, then the road markings
- the sky follows the real sun over SKY_LAT/SKY_LON (dawn, day, golden hour, dusk), but never
  gets darker than dawn: at night it keeps the dawn colours and adds stars, the moon and the headlight
- live weather from Open-Meteo (same as Sky Clock): clouds, rain with a wet road, snow
- the bike and rider are always drawn at full brightness, so they stand out

Works on 64x32 and 32x32. Settings: SKY_LAT / SKY_LON, SKY_WEATHER=0 to turn weather off.
"""

import math
import random
from datetime import datetime, timedelta

import numpy as np
from PIL import Image, ImageDraw

from sky_display import Weather, sun_position
from utils import Display, run

SPEED_FAR, SPEED_MID, SPEED_ROAD = 0.04, 0.15, 0.45   # px per frame at 10 fps

NIGHT = ((45, 45, 100), (205, 122, 88), 0.55)        # darkest it ever gets: the dawn look
DAY = ((60, 120, 200), (160, 205, 240), 1.0)
DAWN = ((55, 60, 120), (240, 150, 95), 0.7)
GOLDEN = ((45, 45, 110), (255, 150, 70), 0.75)
# (sun altitude in degrees, (sky top, horizon, light)) while the sun rises and sets
MORNING = [(-6, NIGHT), (0, DAWN), (12, DAY)]
EVENING = [(-5, NIGHT), (2, GOLDEN), (12, DAY)]
MIN_LIGHT = NIGHT[2]

RED, RED_LIGHT, CHROME = (225, 30, 25), (255, 120, 100), (235, 238, 242)
LEATHER, HELMET = (150, 110, 75), (250, 240, 205)


def lerp(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


def mix(a, b, k):
    return lerp(a, b, max(0.0, min(1.0, k)))


def dim(col, light):
    return tuple(int(v * light) for v in col)


def sky_at(alt, rising):
    keys = MORNING if rising else EVENING
    if alt <= keys[0][0]:
        return keys[0][1]
    for (a0, (t0, h0, l0)), (a1, (t1, h1, l1)) in zip(keys, keys[1:]):
        if alt <= a1:
            k = (alt - a0) / (a1 - a0)
            return lerp(t0, t1, k), lerp(h0, h1, k), l0 + (l1 - l0) * k
    return keys[-1][1]


def skyline(x):
    """Mountain top row at x; repeats every 64 px."""
    return 17 - int(4 + 3 * math.sin(2 * math.pi * x / 64) + 2 * math.sin(2 * math.pi * x / 21.333 + 1)
                    + 1.2 * math.sin(2 * math.pi * x / 12.8))


class RoadTrip:
    fps = 10

    def __init__(self, display: Display, weather=None, now=None):
        self.d = display
        self.w = display.width
        self.weather = weather or Weather()
        self.now = now or (lambda: datetime.now().astimezone())
        self.t = 0
        rnd = random.Random(7)
        self.stars = [(rnd.randrange(self.w), rnd.randrange(1, 12)) for _ in range(self.w // 2)]
        self.drops = [(rnd.randrange(self.w + 8), rnd.randrange(32)) for _ in range(self.w)]
        self.bike_x = (self.w - 32) // 2 if self.w > 32 else 0
        self.sun = None
        self.sun_checked = None

    def _sun(self, now):
        """(azimuth, altitude, rising), recalculated once a minute."""
        if self.sun_checked is None or abs((now - self.sun_checked).total_seconds()) >= 60:
            az, alt = sun_position(now)
            rising = sun_position(now + timedelta(minutes=10))[1] > alt
            self.sun, self.sun_checked = (az, alt, rising), now
        return self.sun

    def frame(self):
        d, w, t = self.d, self.w, self.t
        self.t += 1
        now = self.now()
        az, alt, rising = self._sun(now)
        wx = self.weather.now
        clouds = wx.get("clouds", 0.25)
        rain = min(1.0, wx.get("rain", 0) / 1.5 + (0.3 if wx.get("rain") else 0))
        snow = min(1.0, wx.get("snow", 0) / 1.0 + (0.4 if wx.get("snow") else 0))
        if rain or snow:
            clouds = max(clouds, 0.8)

        top, hor, light = sky_at(alt, rising)
        grey = dim((150, 150, 158), max(light, 0.2))
        top, hor = mix(top, grey, clouds * 0.85), mix(hor, grey, clouds * 0.85)
        light = max(MIN_LIGHT, light * (1 - 0.35 * clouds))
        night = alt < -4
        day = alt > -1

        im = Image.new("RGB", (w, 32))
        dr = ImageDraw.Draw(im)
        for y in range(17):
            dr.line((0, y, w - 1, y), fill=lerp(top, hor, y / 16))
        if night and clouds < 0.7:
            for i, (x, y) in enumerate(self.stars):
                if (t // 7 + i) % 9:
                    dr.point((x, y), fill=(160, 160, 190))
        if day and clouds < 0.8:      # sun on the right-hand side, below the clock
            k = max(0.0, min(1.0, (az + 110) / 220))
            sx, sy = w - 10 + k * 7, 14 - max(0.0, min(1.0, alt / 40)) * 6
            sun = (255, 230, 150) if alt > 15 else (255, 190, 110)
            dr.ellipse((sx - 2, sy - 2, sx + 2, sy + 2), fill=mix(sun, hor, clouds))
        elif night and clouds < 0.8:
            mx = w - 8
            dr.ellipse((mx, 9, mx + 4, 13), fill=(225, 225, 205))
            dr.point((mx + 3, 10), fill=(170, 170, 160))
            dr.point((mx + 1, 12), fill=(190, 190, 175))

        far = int(t * SPEED_FAR)
        mcol = dim((95, 70, 115), max(light, 0.4))
        cap = dim((235, 230, 240), max(light, 0.3))
        for x in range(w):
            top_y = skyline(x + far)
            dr.line((x, top_y, x, 16), fill=mcol)
            if top_y <= 9 + int(snow * 4):
                dr.point((x, top_y), fill=cap)
        if clouds > 0.15:
            n = 2 + int(clouds * 3) * w // 32
            cc = dim(mix((235, 235, 240), (120, 120, 130), clouds), max(light, 0.25))
            for i in range(n):
                x = (i * (w + 12) / n - t * 0.06) % (w + 12) - 8     # drift left with the scenery
                y = 2 + (i * 5) % 7
                dr.ellipse((x, y, x + 8, y + 3), fill=cc)
                dr.ellipse((x + 3, y - 1, x + 7, y + 2), fill=cc)

        lake = dim(mix((40, 75, 130), hor, 0.3), max(light, 0.3))
        dr.rectangle((0, 17, w - 1, 21), fill=lake)
        glint = mix((255, 200, 130) if day else (200, 200, 180), lake, clouds)
        for x in range(0, w, 6):
            dr.point((int(x - t * SPEED_MID) % w, 19), fill=glint)
        tree = dim((25, 70, 35), max(light, 0.25))
        for base in range(3, w, 32):
            for off, h in ((0, 6), (10, 8), (21, 6)):
                x = int(base + off - t * SPEED_MID) % w
                dr.line((x, 21 - h, x, 21), fill=tree)
                dr.line((x + 1, 23 - h, x + 1, 21), fill=dim(tree, 0.75))
                if snow:
                    dr.point((x, 21 - h), fill=(220, 220, 230))

        road = dim(mix((45, 45, 50), (70, 70, 80), rain), max(light, 0.45))
        dr.rectangle((0, 22, w - 1, 31), fill=road)
        if snow:
            dr.line((0, 22, w - 1, 22), fill=dim((220, 220, 230), max(light, 0.4)))
        for x in range(0, w + 8, 8):
            xx = int(x - t * SPEED_ROAD) % (w + 8) - 4
            dr.line((xx, 30, xx + 3, 30), fill=dim((200, 190, 140), max(light, 0.4)))

        headlight = night or rain > 0.3
        self._bike(dr, t, road, headlight)

        if rain:
            for x0, y0 in self.drops[: int(len(self.drops) * 0.45 * rain)]:
                yy = (y0 + t * 1.6) % 32
                xx = (x0 - t * 0.5 - yy * 0.3) % (w + 4) - 2
                dr.line((xx, yy, xx, yy + 1), fill=dim((130, 150, 190), max(light, 0.55)))
            for x in range(1, w, 5):
                dr.point(((x - int(t * SPEED_ROAD)) % w, 26), fill=mix(road, hor, 0.5))
        if snow:
            for i, (x0, y0) in enumerate(self.drops[: int(len(self.drops) * 0.75 * snow)]):
                yy = (y0 + t * 0.35) % 32
                xx = (x0 - t * 0.25 + 1.5 * math.sin((t + i * 13) / 12)) % (w + 2) - 1
                dr.point((xx, yy), fill=(235, 235, 245))

        d.image(np.asarray(im, dtype=np.uint8))
        time_str = d.time_str()
        if d.wide:
            d.text(d.font_large, 1, 7, d.white, time_str)
        else:
            d.text(d.font_small, 1, 6, d.white, time_str)

    def _bike(self, dr, t, road, headlight):
        """Café racer riding to the right, always at full brightness."""
        o = self.bike_x
        if headlight:   # beam on the road ahead
            for i, h in enumerate((1, 2, 3, 3)):
                x = o + 23 + i * 2
                dr.line((x, 27 - h // 2, x, 27 + h // 2), fill=mix((255, 230, 160), road, 0.35 + i * 0.15))
        y = -1 if (t // 6) % 14 == 5 else 0     # small bump now and then
        for wx, phase in ((o + 7, 0.0), (o + 22, 1.3)):
            dr.ellipse((wx - 4, 23, wx + 4, 31), outline=(150, 150, 158))
            a = t * SPEED_ROAD / 4 + phase        # clockwise, it rides to the right
            dr.line((wx, 27, wx + round(2.6 * math.cos(a)), 27 + round(2.6 * math.sin(a))), fill=(190, 190, 198))
            dr.point((wx, 27), fill=CHROME)
        dr.line((o + 7, 27, o + 13, 25 + y), fill=CHROME)                       # swingarm
        dr.rectangle((o + 11, 23 + y, o + 16, 26 + y), fill=(150, 150, 158))    # engine
        dr.line((o + 12, 24 + y, o + 15, 24 + y), fill=CHROME)
        dr.line((o + 10, 26 + y, o + 2, 25 + y), fill=CHROME)                   # exhaust
        dr.polygon([(o + 12, 19 + y), (o + 19, 19 + y), (o + 20, 22 + y), (o + 12, 22 + y)], fill=RED)  # tank
        dr.line((o + 13, 19 + y, o + 18, 19 + y), fill=RED_LIGHT)
        dr.line((o + 5, 21 + y, o + 11, 21 + y), fill=(70, 55, 45))             # seat
        dr.point((o + 4, 20 + y), fill=RED)
        dr.line((o + 20, 19 + y, o + 22, 27), fill=CHROME)                      # fork
        dr.rectangle((o + 21, 18 + y, o + 22, 19 + y), fill=(255, 240, 200))    # headlight
        dr.line((o + 8, 20 + y, o + 12, 15 + y), fill=LEATHER)                  # rider
        dr.line((o + 9, 20 + y, o + 13, 15 + y), fill=LEATHER)
        dr.line((o + 13, 16 + y, o + 19, 18 + y), fill=LEATHER)
        dr.ellipse((o + 12, 12 + y, o + 15, 15 + y), fill=HELMET)
        dr.point((o + 15, 14 + y), fill=(30, 30, 30))


if __name__ == "__main__":
    run(RoadTrip)
