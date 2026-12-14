"""Conservative identity matching and fixture-based discovery; no outbound traffic."""
from dataclasses import dataclass
from enum import Enum
import re
import unicodedata
from urllib.parse import urlsplit

class Match(str,Enum):
    NONE='no_match'
    REVIEW='manual_review'
    HIGH='high_confidence'

def normalize(value):
    return ' '.join(unicodedata.normalize('NFKC',value).casefold().split())

def phone(value):
    # Only compare full US numbers; do not infer international equivalence.
    digits=re.sub(r'[^0-9]','',value)
    if len(digits)==11 and digits.startswith('1'): digits=digits[1:]
    return digits if len(digits)==10 else ''

def values(attributes, field):
    v=attributes.get(field,[])
    return [v] if isinstance(v,str) else v

def normalized_set(attributes, field):
    from .address_variants import canonical
    f=phone if field=='phones' else canonical if field=='addresses' else normalize
    return {n for v in values(attributes,field) if (n:=f(v))}

@dataclass(frozen=True)
class Listing:
    broker_id: str
    listing_id: str
    url: str
    attributes: dict

    def validate(self,broker):
        if self.broker_id!=broker.id or not re.fullmatch(r'[a-zA-Z0-9_-]{1,128}',self.listing_id):
            raise ValueError('Invalid listing identity')
        p=urlsplit(self.url)
        if p.scheme!='https' or not p.hostname or p.username or p.password or p.port not in (None,443):
            raise ValueError('Invalid listing URL')
        if p.hostname!=broker.domain and not p.hostname.endswith('.'+broker.domain):
            raise ValueError('Listing outside broker domain')
        if len(self.url)>2048 or not isinstance(self.attributes,dict):
            raise ValueError('Invalid listing evidence')
        allowed={'legal_name','aliases','addresses','emails','phones','birth_date'}
        if not set(self.attributes)<=allowed: raise ValueError('Unexpected listing attributes')
        for v in self.attributes.values():
            items=[v] if isinstance(v,str) else v
            if not isinstance(items,list) or len(items)>30 or any(not isinstance(s,str) or len(s)>500 for s in items):
                raise ValueError('Invalid attribute')
        return self

def match(profile, listing):
    """Names alone never authorize a removal. Conflicting strong identifiers require review."""
    a=profile['attributes']
    b=listing.attributes
    left=normalized_set(a,'legal_name')|normalized_set(a,'aliases')
    right=normalized_set(b,'legal_name')|normalized_set(b,'aliases')
    if not left or not right or not left&right:
        return Match.NONE
    equal=set()
    conflict=set()
    for field in ('emails','phones','addresses','birth_date'):
        p,q=normalized_set(a,field),normalized_set(b,field)
        if p and q:
            if q-p: conflict.add(field)
            elif p&q: equal.add(field)
    if conflict:
        return Match.REVIEW
    # Require two independent corroborating fields including a contact identifier.
    if len(equal)>=2 and equal&{'emails','phones'}:
        return Match.HIGH
    return Match.REVIEW

class FixtureScanner:
    """Explicitly synthetic offline adapter; no Playwright or real broker access."""
    def __init__(self,records):
        self.records=tuple(records)
    def scan(self,broker,profile):
        if not broker.domain.endswith('.invalid'):
            raise ValueError('Fixture scanner accepts reserved synthetic domains only')
        if profile.get('authorization') not in ('self','explicit_subject_consent'):
            raise ValueError('Subject authorization required')
        seen=set()
        result=[]
        for row in self.records:
            if row.broker_id!=broker.id: continue
            row.validate(broker)
            if row.listing_id in seen: continue
            seen.add(row.listing_id)
            result.append((row,match(profile,row)))
        return result
