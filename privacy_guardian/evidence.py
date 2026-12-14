"""Conservative, offline matching of an operator-supplied single-record excerpt.

Never fetches a page, establishes source authenticity, or infers absence.
"""
import re
from .discovery import normalize,normalized_set,phone

MAX_BYTES=64*1024
EMAIL=re.compile(r"(?<![A-Za-z0-9.!#$%&'*+/=?^_~-])[A-Za-z0-9.!#$%&'*+/=?^_~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+(?![A-Za-z0-9-])",re.ASCII)
PHONE=re.compile(r'(?<![\w\d])(?:\+?1[ .-]?)?(?:\([0-9]{3}\)|[0-9]{3})[ .-]?[0-9]{3}[ .-]?[0-9]{4}(?![\w\d])')

def assess(profile,text):
    if not isinstance(text,str) or not text.strip() or len(text.encode('utf-8'))>MAX_BYTES:
        raise ValueError('A bounded plain-text excerpt is required')
    if profile.get('authorization')!='self':raise ValueError('Active self profile required')
    attrs=profile['attributes']
    names=normalized_set(attrs,'legal_name')|normalized_set(attrs,'aliases')
    content=normalize(text)
    matched_name=any(re.search(r'(?<!\w)'+re.escape(n)+r'(?!\w)',content) for n in names if len(n)>=3)
    expected_email=normalized_set(attrs,'emails')
    expected_phone=normalized_set(attrs,'phones')
    found_email={normalize(m.group()) for m in EMAIL.finditer(text)}
    found_phone={p for m in PHONE.finditer(text) if (p:=phone(m.group()))}
    email_match=bool(expected_email&found_email)
    phone_match=bool(expected_phone&found_phone)
    conflicting=bool((found_email-expected_email) or (found_phone-expected_phone))
    # Require all three independent fields; unrelated contact details mean manual review.
    confirmed=matched_name and email_match and phone_match and not conflicting
    return {'name_match':matched_name,'email_match':email_match,'phone_match':phone_match,
            'conflicting_contacts':conflicting,'classification':'corroborated_presence' if confirmed else 'inconclusive',
            'absence_established':False,'source_authenticated':False}
