"""USB backend for Android (Chaquopy). Uses android.hardware.usb instead of libusb."""

import time
from collections import namedtuple

from java import jarray, jbyte, jclass, cast
from com.chaquo.python import Python

from . import *
from .generic import *

_Endpoint = namedtuple('_Endpoint', 'bmAttributes, bEndpointAddress')
_CHUNK = 16384
_TIMEOUT = 5000
_PERMISSION_WAIT = 25
_ACTION = 'pmca.android.USB_PERMISSION'

_UsbDevice = jclass('android.hardware.usb.UsbDevice')


def _app():
 return Python.getPlatform().getApplication()


def _manager():
 Context = jclass('android.content.Context')
 return _app().getSystemService(Context.USB_SERVICE)


def _tojbytes(data):
 data = bytes(data)
 try:
  return jarray(jbyte)(data)
 except Exception:
  return jarray(jbyte)([b - 256 if b > 127 else b for b in data])


def _tobytes(buf, n):
 try:
  return bytes(buf)[:n]
 except Exception:
  return bytes(b & 0xff for b in buf[:n])


def _ensurePermission(mgr, dev):
 """Ask for USB permission and wait for the answer (the camera re-enumerates when it switches mode)"""
 if mgr.hasPermission(dev):
  return
 Intent = jclass('android.content.Intent')
 PendingIntent = jclass('android.app.PendingIntent')
 app = _app()
 intent = Intent(_ACTION).setPackage(app.getPackageName())
 pi = PendingIntent.getBroadcast(app, 0, intent, PendingIntent.FLAG_MUTABLE)
 mgr.requestPermission(dev, pi)
 deadline = time.time() + _PERMISSION_WAIT
 while time.time() < deadline:
  if mgr.hasPermission(dev):
   return
  time.sleep(.3)
 raise Exception('USB permission denied for %04x:%04x' % (dev.getVendorId(), dev.getProductId()))


def _listDevices(vendor, classType):
 mgr = _manager()
 for obj in mgr.getDeviceList().values().toArray():
  dev = cast(_UsbDevice, obj)
  if dev.getVendorId() != vendor or dev.getInterfaceCount() == 0:
   continue
  if dev.getInterface(0).getInterfaceClass() != classType:
   continue
  _ensurePermission(mgr, dev)
  yield UsbDeviceHandle(dev, dev.getVendorId(), dev.getProductId())


class UsbBackend(BaseUsbBackend):
 """Bulk/control transfers through UsbDeviceConnection"""

 def __init__(self, device):
  self.dev = device
  self.conn = _manager().openDevice(device)
  if self.conn is None:
   raise Exception('Cannot open USB device')
  self.iface = device.getInterface(0)
  if not self.conn.claimInterface(self.iface, True):
   raise Exception('Cannot claim USB interface')
  self.eps = {}
  for i in range(self.iface.getEndpointCount()):
   ep = self.iface.getEndpoint(i)
   self.eps[ep.getAddress()] = ep

 def __del__(self):
  try:
   self.conn.releaseInterface(self.iface)
   self.conn.close()
  except Exception:
   pass

 def getId(self):
  return self.dev.getVendorId(), self.dev.getProductId()

 def getEndpoints(self):
  # Android UsbEndpoint.getType() uses the same values as bmAttributes & 3 (2 = bulk)
  return [_Endpoint(ep.getType(), ep.getAddress()) for ep in self.eps.values()]

 def reset(self):
  pass  # claimInterface(force=True) already detaches kernel drivers

 def clearHalt(self, ep):
  self._control(0x02, 0x01, 0, ep, b'')  # CLEAR_FEATURE(ENDPOINT_HALT)

 def read(self, ep, length, timeout=None):
  epObj = self.eps[ep]
  out = bytearray()
  while len(out) < length:
   n = min(_CHUNK, length - len(out))
   buf = jarray(jbyte)(n)
   got = self.conn.bulkTransfer(epObj, buf, n, timeout or _TIMEOUT)
   if got < 0:
    if out:
     break
    raise GenericUsbException()
   out += _tobytes(buf, got)
   if got < n:
    break
  return bytes(out)

 def write(self, ep, data):
  epObj = self.eps[ep]
  data = bytes(data)
  for off in range(0, len(data), _CHUNK):
   chunk = data[off:off + _CHUNK]
   if self.conn.bulkTransfer(epObj, _tojbytes(chunk), len(chunk), _TIMEOUT) != len(chunk):
    raise GenericUsbException()

 def _control(self, requestType, request, value, index, data):
  arr = _tojbytes(data) if data else None
  if self.conn.controlTransfer(requestType, request, value, index, arr, len(data), _TIMEOUT) < 0:
   raise GenericUsbException()

 def classInterfaceRequestOut(self, request, value, index, data=b''):
  self._control(0x21, request, value, index, data)  # OUT | CLASS | INTERFACE

 def vendorRequestOut(self, request, value, index, data=b''):
  self._control(0x43, request, value, index, data)  # OUT | VENDOR | OTHER


class _UsbContext(BaseUsbContext):
 def __init__(self, name, classType, driverClass):
  super(_UsbContext, self).__init__('android-%s' % name, classType)
  self._driverClass = driverClass

 def listDevices(self, vendor):
  return _listDevices(vendor, self.classType)

 def openDevice(self, device):
  return self._driverClass(UsbBackend(device.handle))


class MscContext(_UsbContext):
 def __init__(self):
  super(MscContext, self).__init__('MSC', USB_CLASS_MSC, None)

 def openDevice(self, device):
  backend = UsbBackend(device.handle)
  protocol = device.handle.getInterface(0).getInterfaceProtocol()
  if protocol in (0, 1):
   return MscCbiDriver(backend)
  elif protocol == 0x50:
   return MscBbbDriver(backend)
  raise Exception('Invalid protocol')


class MtpContext(_UsbContext):
 def __init__(self):
  super(MtpContext, self).__init__('MTP', USB_CLASS_PTP, MtpDriver)


class VendorSpecificContext(_UsbContext):
 def __init__(self):
  super(VendorSpecificContext, self).__init__('vendor-specific', USB_CLASS_VENDOR_SPECIFIC, GenericUsbDriver)
