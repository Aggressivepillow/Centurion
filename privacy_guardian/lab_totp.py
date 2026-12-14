"""Local laboratory TOTP (RFC 6238, SHA-1, six digits, 30 seconds).

Authenticator seed supplied by the operator; no persistent enrollment or recovery.
Replay protection is process-local. Use a separate authenticator device.
"""
import base64
import hashlib
import hmac
import re
import struct
import time

def decode_seed(value):
    if not isinstance(value,str) or not re.fullmatch(r'[A-Z2-7]{32,64}',value):
        raise ValueError('Expected uppercase unpadded Base32 seed')
    key=base64.b32decode(value+'='*((-len(value))%8),casefold=False)
    if not 20<=len(key)<=40 or base64.b32encode(key).decode().rstrip('=')!=value:
        raise ValueError('Invalid authenticator seed')
    return key

def code(key,counter):
    digest=hmac.new(key,struct.pack('>Q',counter),hashlib.sha1).digest()
    offset=digest[-1]&15
    number=struct.unpack('>I',digest[offset:offset+4])[0]&0x7fffffff
    return f'{number%1000000:06d}'

class Totp:
    def __init__(self,seed,*,clock=time.time):
        self._key=decode_seed(seed);self.clock=clock;self.last=-1
    def consume(self,value):
        # Called under the session manager's lock.
        if not isinstance(value,str) or not re.fullmatch(r'[0-9]{6}',value):return False
        now=int(self.clock()//30)
        matches=[n for n in range(max(0,now-1),now+2) if hmac.compare_digest(code(self._key,n),value)]
        if not matches or max(matches)<=self.last:return False
        self.last=max(matches)
        return True
