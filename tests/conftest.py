"""Fixtures, including a simulated SP110E (LED Hue) controller."""
import pytest
import custom_components.uniled.lib.ble.device  # before the HA test config shadows it
from bleak.exc import BleakError
from unittest.mock import patch

@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations, mock_bluetooth):
    yield

class Char:
    uuid = "0000ffe1-0000-1000-8000-00805f9b34fb"; handle = 12
class Services:
    def get_characteristic(self, u): return Char() if u == Char.uuid else None

class SP110E:
    """The physical controller: state survives disconnects."""
    def __init__(self):
        self.on=1; self.fx=0x79; self.speed=50; self.level=200; self.chip=3; self.order=0; self.px=100
        self.rgb=[255,0,0]; self.w=0; self.log=[]; self.reachable=True; self.clients=[]; self.fail_notify=0; self.fail_write=0
    def status(self):
        return bytearray([self.on,self.fx,self.speed,self.level,self.chip,self.order,*self.px.to_bytes(2,"big"),*self.rgb,self.w])
    @property
    def connected(self): return [c for c in self.clients if c.is_connected]

class Client:
    address = "0C:FC:85:0B:B8:EC"
    def __init__(self, dev, cb): self.dev=dev; self.cb=cb; self.is_connected=True; self.services=Services(); self.n=None
    async def start_notify(self, c, h):
        if self.dev.fail_notify: self.dev.fail_notify-=1; raise BleakError("notify")
        self.n=h
    async def clear_cache(self): pass
    async def disconnect(self): self.is_connected=False; self.cb(self)
    async def write_gatt_char(self, c, d, r=None):
        v=self.dev
        if not v.reachable: self.is_connected=False; self.cb(self); raise BleakError("gone")
        if v.fail_write: v.fail_write-=1; raise BleakError("write")
        assert len(d)==4
        a,b,e,cmd=d; v.log.append(bytes(d).hex())
        if cmd==0x10:
            if self.n: self.n(Char(), v.status())
        elif cmd==0xAA: v.on=1
        elif cmd==0xAB: v.on=0
        elif cmd==0x1E: v.rgb=[a,b,e]; v.fx=0x79
        elif cmd==0x2C: v.fx=a
        elif cmd==0x06: v.fx=0
        elif cmd==0x03: v.speed=a
        elif cmd==0x2A: v.level=a
        elif cmd==0x69: v.w=a
        elif cmd==0x3C: v.order=a
        elif cmd==0x1C: v.chip=a
        elif cmd==0x2D: v.px=a*256+b

@pytest.fixture
def lights():
    dev=SP110E()
    async def connect(cls, ble, name, cb, **kw):
        assert kw["ble_device_callback"]() is not None
        if not dev.reachable: raise BleakError("unreachable")
        c=Client(dev,cb); dev.clients.append(c); return c
    async def noop(*a, **k): return None
    m="custom_components.uniled.lib.ble.device."
    with patch(m+"establish_connection",connect), patch(m+"close_stale_connections",noop), patch("custom_components.uniled.close_stale_connections",noop), patch(m+"UNILED_BLE_COMMAND_SETTLE_DELAY",0), patch(m+"UNILED_BLE_NOTFICATION_TIMEOUT",0.2), patch(m+"UNILED_BLE_ERROR_BACKOFF_TIME",0):
        yield dev
