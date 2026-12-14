"""Windows current-user DPAPI, no machine-wide protection or interactive prompt."""
import ctypes
import sys
from ctypes import wintypes

class Blob(ctypes.Structure):
    _fields_=[('cbData',wintypes.DWORD),('pbData',ctypes.POINTER(ctypes.c_ubyte))]

def transform(data,entropy,protect):
    if sys.platform!='win32':raise ValueError('Windows DPAPI required')
    if not isinstance(data,bytes) or not 1<=len(data)<=16384 or not isinstance(entropy,bytes) or not entropy:raise ValueError('Invalid credential input')
    def blob(value):
        buf=(ctypes.c_ubyte*len(value)).from_buffer_copy(value)
        return Blob(len(value),ctypes.cast(buf,ctypes.POINTER(ctypes.c_ubyte))),buf
    src,srcbuf=blob(data);extra,extrabuf=blob(entropy);out=Blob()
    crypt=ctypes.WinDLL('crypt32',use_last_error=True)
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    free=kernel.LocalFree;free.argtypes=[ctypes.c_void_p];free.restype=ctypes.c_void_p
    ptr=ctypes.POINTER(Blob)
    if protect:
        fn=crypt.CryptProtectData
        fn.argtypes=[ptr,wintypes.LPCWSTR,ptr,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ptr]
        args=(ctypes.byref(src),'Privacy Guardian local review',ctypes.byref(extra),None,None,1,ctypes.byref(out))
    else:
        fn=crypt.CryptUnprotectData
        fn.argtypes=[ptr,ctypes.c_void_p,ptr,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ptr]
        args=(ctypes.byref(src),None,ctypes.byref(extra),None,None,1,ctypes.byref(out))
    fn.restype=wintypes.BOOL
    try:
        if not fn(*args):raise ValueError('DPAPI operation failed')
        if not 1<=out.cbData<=16384:raise ValueError('Invalid DPAPI output')
        return ctypes.string_at(out.pbData,out.cbData)
    finally:
        ctypes.memset(srcbuf,0,len(data))
        if out.pbData:
            ctypes.memset(out.pbData,0,out.cbData)
            free(ctypes.cast(out.pbData,ctypes.c_void_p))

def protect(data,entropy):return transform(data,entropy,True)
def unprotect(data,entropy):return transform(data,entropy,False)
