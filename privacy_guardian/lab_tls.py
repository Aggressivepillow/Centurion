"""Validate an operator-provided local TLS certificate/key pair before serving."""
import ipaddress
import os
import ssl
import stat
from pathlib import Path
from datetime import datetime,timezone
from cryptography import x509

def validate(cert,key):
    cert,key=Path(cert),Path(key)
    for p in (cert,key):
        st=p.lstat()
        if not stat.S_ISREG(st.st_mode) or getattr(st,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0) or not 1<=st.st_size<=128*1024:
            raise ValueError('Regular bounded TLS files required')
    if os.name=='posix' and stat.S_IMODE(key.stat().st_mode)&0o077:raise ValueError('Private TLS key permissions required')
    certificate=x509.load_pem_x509_certificate(cert.read_bytes())
    now=datetime.now(timezone.utc)
    if not certificate.not_valid_before_utc<=now<=certificate.not_valid_after_utc:raise ValueError('Certificate expired or not yet valid')
    san=certificate.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    if ipaddress.ip_address('127.0.0.1') not in san.get_values_for_type(x509.IPAddress):raise ValueError('Loopback IP subject alternative name required')
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);context.minimum_version=ssl.TLSVersion.TLSv1_2
    # Non-interactive password callback: reject encrypted/unusable key files here.
    context.load_cert_chain(str(cert),str(key),password=lambda:'')
    return True
