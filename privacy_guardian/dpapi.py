"""Windows current-user DPAPI, no machine-wide protection or interactive prompt."""
import ctypes
import sys
from ctypes import wintypes

MAX_DATA=16384
MAX_ENTROPY=1024
LOAD_LIBRARY_SEARCH_SYSTEM32=0x00000800

class Blob(ctypes.Structure):
    _fields_=[('cbData',wintypes.DWORD),('pbData',ctypes.POINTER(ctypes.c_ubyte))]

def transform(data,entropy,protect):
    if sys.platform!='win32':raise ValueError('Windows DPAPI required')
    if type(protect) is not bool or not isinstance(data,bytes) or not 1<=len(data)<=MAX_DATA or not isinstance(entropy,bytes) or not 1<=len(entropy)<=MAX_ENTROPY:raise ValueError('Invalid credential input')
    def blob(value):
        buf=(ctypes.c_ubyte*len(value)).from_buffer_copy(value)
        return Blob(len(value),ctypes.cast(buf,ctypes.POINTER(ctypes.c_ubyte))),buf
    # Constrain Windows system-library resolution; never consult the current
    # directory or an application-supplied DLL directory for these names.
    crypt=ctypes.WinDLL('crypt32.dll',use_last_error=True,winmode=LOAD_LIBRARY_SEARCH_SYSTEM32)
    kernel=ctypes.WinDLL('kernel32.dll',use_last_error=True,winmode=LOAD_LIBRARY_SEARCH_SYSTEM32)
    free=kernel.LocalFree;free.argtypes=[ctypes.c_void_p];free.restype=ctypes.c_void_p
    ptr=ctypes.POINTER(Blob)
    if protect:
        fn=crypt.CryptProtectData
        fn.argtypes=[ptr,wintypes.LPCWSTR,ptr,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ptr]
    else:
        fn=crypt.CryptUnprotectData
        fn.argtypes=[ptr,ctypes.c_void_p,ptr,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ptr]
    fn.restype=wintypes.BOOL
    src,srcbuf=blob(data)
    try:
        extra,extrabuf=blob(entropy)
        try:
            out=Blob()
            args=(ctypes.byref(src),'Privacy Guardian local review' if protect else None,ctypes.byref(extra),None,None,1,ctypes.byref(out))
            try:
                if not fn(*args):raise ValueError('DPAPI operation failed')
                if not out.pbData or not 1<=out.cbData<=MAX_DATA:raise ValueError('Invalid DPAPI output')
                return ctypes.string_at(out.pbData,out.cbData)
            finally:
                if out.pbData:
                    # Do not use an out-of-policy native length for a write.
                    try:
                        if 1<=out.cbData<=MAX_DATA:ctypes.memset(out.pbData,0,out.cbData)
                    finally:free(ctypes.cast(out.pbData,ctypes.c_void_p))
        finally:ctypes.memset(extrabuf,0,len(entropy))
    finally:ctypes.memset(srcbuf,0,len(data))

def protect(data,entropy):return transform(data,entropy,True)
def unprotect(data,entropy):return transform(data,entropy,False)
