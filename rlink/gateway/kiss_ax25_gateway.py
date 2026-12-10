"""KISS/AX.25 UI-frame codec and guarded host gateway.

This module is deliberately conservative: RX is available without TX
authorization. TX is disabled by default, plaintext-only, callsign-gated,
and never automatically bridges traffic from another transport.
"""
from __future__ import annotations
import os, re, socket, threading, time

FEND=0xC0; FESC=0xDB; TFEND=0xDC; TFESC=0xDD
AX25_UI=0x03; AX25_NO_LAYER3=0xF0
CALL=re.compile(r"^[A-Z0-9]{1,6}(?:-[0-9]{1,2})?$")

class KISSError(ValueError): pass

def _address(call, last=False, repeated=False):
    call=str(call).upper()
    if not CALL.fullmatch(call): raise KISSError("invalid AX.25 callsign/SSID")
    if "-" in call: base,ssid=call.split("-",1); ssid=int(ssid)
    else: base,ssid=call,0
    if ssid>15: raise KISSError("SSID out of range")
    padded=base.ljust(6)
    out=bytearray((ord(ch)<<1) for ch in padded)
    out.append(0x60 | (ssid<<1) | (0x80 if last else 0) | (0x80 if repeated else 0))
    return bytes(out)

def encode_ax25_ui(source, destination, info, path=()):
    if not isinstance(info, bytes) or not info or len(info)>256: raise KISSError("AX.25 information must be 1..256 bytes")
    if any(b<0x20 or b>0x7e for b in info): raise KISSError("KISS/AX.25 bridge accepts printable plaintext only")
    addresses=[_address(destination),_address(source)] + [_address(p) for p in path]
    addresses[-1]=addresses[-1][:-1]+bytes([addresses[-1][-1]|0x80])
    return b"".join(addresses)+bytes([AX25_UI,AX25_NO_LAYER3])+info

def decode_ax25_ui(frame):
    if not isinstance(frame,bytes) or len(frame)<16: raise KISSError("short AX.25 frame")
    addresses=[];i=0
    while i+7<=len(frame):
        a=frame[i:i+7];i+=7
        call="".join(chr(x>>1) for x in a[:6]).strip()
        ssid=(a[6]>>1)&15
        addresses.append(call+("-"+str(ssid) if ssid else ""))
        if a[6]&1: break
        if len(addresses)>10: raise KISSError("too many digipeater addresses")
    if i+2>len(frame) or len(addresses)<2: raise KISSError("malformed AX.25 address list")
    if frame[i]!=AX25_UI or frame[i+1]!=AX25_NO_LAYER3: raise KISSError("only UI/no-layer-3 frames are accepted")
    payload=frame[i+2:]
    if not payload or any(b<0x20 or b>0x7e for b in payload): raise KISSError("non-plaintext AX.25 payload rejected")
    return {"destination":addresses[0],"source":addresses[1],"path":addresses[2:],"payload":payload.decode("ascii")}

def kiss_encode(frame, port=0):
    if not 0<=port<=15: raise KISSError("KISS port out of range")
    raw=bytes([port<<4])+frame
    escaped=bytearray([FEND])
    for b in raw:
        if b==FEND: escaped.extend([FESC,TFEND])
        elif b==FESC: escaped.extend([FESC,TFESC])
        else: escaped.append(b)
    escaped.append(FEND)
    return bytes(escaped)

def kiss_decode(packet):
    if len(packet)<3 or packet[0]!=FEND or packet[-1]!=FEND: raise KISSError("invalid KISS packet")
    raw=bytearray();i=1
    while i<len(packet)-1:
        b=packet[i];i+=1
        if b==FESC:
            if i>=len(packet)-1: raise KISSError("truncated KISS escape")
            x=packet[i];i+=1
            if x==TFEND:b=FEND
            elif x==TFESC:b=FESC
            else:raise KISSError("invalid KISS escape")
        raw.append(b)
    if not raw or raw[0]&0x0f: raise KISSError("unsupported KISS command (only data frames)")
    return raw[0]>>4,bytes(raw[1:])

class KISSAX25Gateway:
    def __init__(self, host, port, callsign, allowed_destinations=(), tx_enabled=False, operator_token=None, path=(), timeout=3):
        self.host,self.port=host,int(port);self.callsign=str(callsign).upper()
        if not CALL.fullmatch(self.callsign): raise KISSError("valid station callsign required")
        self.allowed={str(x).upper() for x in allowed_destinations}
        self.tx_enabled=bool(tx_enabled);self.operator_token=operator_token or "";self.path=tuple(path);self.timeout=timeout
        self.sock=None;self.rx_buffer=bytearray();self.last_rx=time.time()
    def connect(self):
        self.sock=socket.create_connection((self.host,self.port),timeout=self.timeout);self.sock.settimeout(self.timeout);return True
    def close(self):
        if self.sock:self.sock.close();self.sock=None
    def receive(self):
        if not self.sock:self.connect()
        data=self.sock.recv(4096)
        if not data:\n            self.close()\n            return []
        self.rx_buffer.extend(data);out=[]
        while FEND in self.rx_buffer:
            start=self.rx_buffer.index(FEND)
            if start:del self.rx_buffer[:start]
            if len(self.rx_buffer)<2:break
            try:end=self.rx_buffer.index(FEND,1)
            except ValueError:break
            packet=bytes(self.rx_buffer[:end+1]);del self.rx_buffer[:end+1]
            if len(packet)<=2:continue
            port,frame=kiss_decode(packet)
            try:decoded=decode_ax25_ui(frame)
            except KISSError:continue
            decoded.update({"port":port,"transport":"ham-kiss","observed_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),"encrypted":False})
            self.last_rx=time.time();out.append(decoded)
        return out
    def send_plaintext(self, destination, text, operator_token):
        if not self.tx_enabled: raise PermissionError("KISS TX is disabled")
        if not self.operator_token or operator_token!=self.operator_token: raise PermissionError("local operator authorization required")
        destination=str(destination).upper()
        if destination not in self.allowed: raise PermissionError("destination callsign not allowlisted")
        if not isinstance(text,str) or not text or len(text.encode("ascii","strict"))>180: raise KISSError("message must be 1..180 ASCII bytes")
        frame=encode_ax25_ui(self.callsign,destination,text.encode("ascii"),self.path)
        if not self.sock:self.connect()
        self.sock.sendall(kiss_encode(frame))
        return {"status":"custody","transport":"ham-kiss","destination_id":destination,"encrypted":False,"operator_authorized":True}
