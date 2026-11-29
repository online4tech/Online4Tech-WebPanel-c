# -*- coding: utf-8 -*-
# online4tech-web-control - Enigma2 plugin (Python 3)
# Starts / stops a web panel on port 9090 and shows IP, port and access PIN.
import os
import random
import signal
import shutil
import socket
import subprocess

from enigma import eTimer
from Plugins.Plugin import PluginDescriptor
from Screens.Screen import Screen
from Components.Label import Label
from Components.ActionMap import ActionMap

PORT = 9090
HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "panel_server.py")
CONF = "/etc/o4t_panel"
PIN_FILE = CONF + "/pin"
PID_FILE = CONF + "/panel.pid"
AUTO_FILE = CONF + "/autostart"


def is_running():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.4)
    try:
        return s.connect_ex(("127.0.0.1", PORT)) == 0
    except Exception:
        return False
    finally:
        s.close()


def get_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "N/A"


def get_pin():
    try:
        os.makedirs(CONF)
    except Exception:
        pass
    try:
        p = open(PIN_FILE).read().strip()
        if p:
            return p
    except Exception:
        pass
    p = str(random.SystemRandom().randint(100000, 999999))
    try:
        with open(PIN_FILE, "w") as f:
            f.write(p)
        os.chmod(PIN_FILE, 0o600)
    except Exception:
        pass
    return p


def start_server():
    if is_running():
        return
    py = shutil.which("python3") or "/usr/bin/python3"
    subprocess.Popen([py, SERVER], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     close_fds=True, start_new_session=True)


def stop_server():
    try:
        os.kill(int(open(PID_FILE).read().strip()), signal.SIGTERM)
    except Exception:
        os.system("pkill -f panel_server.py")


def autostart_on():
    return os.path.exists(AUTO_FILE)


def set_autostart(on):
    try:
        os.makedirs(CONF)
    except Exception:
        pass
    try:
        if on:
            open(AUTO_FILE, "w").close()
        elif os.path.exists(AUTO_FILE):
            os.remove(AUTO_FILE)
    except Exception:
        pass


class O4TWebControlScreen(Screen):
    skin = """
    <screen name="O4TWebControlScreen" position="center,center" size="860,520" title="online4tech-web-control" backgroundColor="#101820" flags="wfNoBorder">
        <eLabel position="0,0" size="860,64" backgroundColor="#0b5cad" />
        <eLabel text="online4tech-web-control" position="24,10" size="700,44" font="Regular;32" valign="center" foregroundColor="#ffffff" backgroundColor="#0b5cad" transparent="1" />
        <widget name="state" position="24,95" size="812,70" font="Regular;48" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#101820" transparent="1" />
        <eLabel position="24,185" size="812,2" backgroundColor="#2a3a4b" />
        <eLabel text="Address" position="40,205" size="200,36" font="Regular;28" foregroundColor="#8fa1b3" backgroundColor="#101820" transparent="1" />
        <widget name="url" position="260,205" size="580,36" font="Regular;30" foregroundColor="#ffffff" backgroundColor="#101820" transparent="1" />
        <eLabel text="PIN" position="40,255" size="200,36" font="Regular;28" foregroundColor="#8fa1b3" backgroundColor="#101820" transparent="1" />
        <widget name="pin" position="260,255" size="580,36" font="Regular;30" foregroundColor="#ffd54f" backgroundColor="#101820" transparent="1" />
        <eLabel text="Auto-start" position="40,305" size="200,36" font="Regular;28" foregroundColor="#8fa1b3" backgroundColor="#101820" transparent="1" />
        <widget name="auto" position="260,305" size="580,36" font="Regular;30" foregroundColor="#ffffff" backgroundColor="#101820" transparent="1" />
        <widget name="hint" position="24,370" size="812,60" font="Regular;24" halign="center" valign="center" foregroundColor="#8fa1b3" backgroundColor="#101820" transparent="1" />
        <eLabel position="0,450" size="860,70" backgroundColor="#1b2733" />
        <eLabel position="24,470" size="22,22" backgroundColor="#00c853" />
        <eLabel text="Open" position="54,464" size="140,34" font="Regular;24" foregroundColor="#ffffff" backgroundColor="#1b2733" transparent="1" />
        <eLabel position="214,470" size="22,22" backgroundColor="#d50000" />
        <eLabel text="Close" position="244,464" size="140,34" font="Regular;24" foregroundColor="#ffffff" backgroundColor="#1b2733" transparent="1" />
        <eLabel position="404,470" size="22,22" backgroundColor="#ffc107" />
        <eLabel text="Auto-start" position="434,464" size="180,34" font="Regular;24" foregroundColor="#ffffff" backgroundColor="#1b2733" transparent="1" />
        <eLabel text="EXIT = Back" position="640,464" size="200,34" font="Regular;24" halign="right" foregroundColor="#9aa7b4" backgroundColor="#1b2733" transparent="1" />
    </screen>"""

    def __init__(self, session):
        Screen.__init__(self, session)
        for n in ("state", "url", "pin", "auto", "hint"):
            self[n] = Label("")
        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions"],
            {"cancel": self.close, "green": self.do_start, "red": self.do_stop,
             "yellow": self.do_auto}, -1)
        self.timer = eTimer()
        try:
            self.timer.callback.append(self.refresh)
        except Exception:
            self.timer_conn = self.timer.timeout.connect(self.refresh)
        self.onLayoutFinish.append(self.first)
        self.onClose.append(self.timer.stop)

    def first(self):
        self["pin"].setText(get_pin())
        self.refresh()
        self.timer.start(1500, False)

    def do_start(self):
        start_server()
        self["hint"].setText("Starting...")

    def do_stop(self):
        stop_server()
        self["hint"].setText("Stopping...")

    def do_auto(self):
        set_autostart(not autostart_on())
        self.refresh()

    def refresh(self):
        if is_running():
            self["state"].setText("OPEN")
            self["hint"].setText("Open the address in a browser and enter the PIN")
        else:
            self["state"].setText("CLOSED")
            self["hint"].setText("Press GREEN to open the panel")
        self["url"].setText("http://%s:%d" % (get_ip(), PORT))
        self["auto"].setText("ON" if autostart_on() else "OFF")


def main(session, **kwargs):
    session.open(O4TWebControlScreen)


def sessionstart(reason, **kwargs):
    if reason == 0 and autostart_on():
        try:
            start_server()
        except Exception:
            pass


def Plugins(**kwargs):
    return [
        PluginDescriptor(name="online4tech-web-control", icon="plugin.png",
                         description="Web panel on port 9090 (commands, install, services, files)",
                         where=[PluginDescriptor.WHERE_PLUGINMENU,
                                PluginDescriptor.WHERE_EXTENSIONSMENU],
                         fnc=main),
        PluginDescriptor(where=PluginDescriptor.WHERE_SESSIONSTART, fnc=sessionstart),
    ]
