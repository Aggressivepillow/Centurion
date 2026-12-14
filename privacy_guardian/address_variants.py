"""Conservative US street-address variants, generated locally.

Not a postal validation service. Unrecognized formats fall back to exact normalized
comparison; never infer apartment numbers, street numbers, cities or ZIP codes.
"""
import re
import unicodedata

MAX_SEARCH_ADDRESSES=8
SUFFIXES={'street':'St','avenue':'Ave','drive':'Dr','road':'Rd','lane':'Ln','court':'Ct','circle':'Cir','boulevard':'Blvd','place':'Pl','terrace':'Ter','way':'Way','parkway':'Pkwy','trail':'Trl','highway':'Hwy'}
SUFFIX_LOOKUP={k:k for k in SUFFIXES}|{v.casefold():k for k,v in SUFFIXES.items()}
STATES=set('AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC'.split())

def clean(value):
    if not isinstance(value,str) or not value.strip() or len(value)>250:
        raise ValueError('Invalid address')
    if any(not c.isprintable() or (not c.isalnum() and not unicodedata.category(c).startswith('M') and c not in " .,#-'’/") for c in value):
        raise ValueError('Unsupported address characters')
    return ' '.join(value.split())

def parse(value):
    """Recognize numbered US street + suffix + optional apartment + city/state/ZIP."""
    try:s=clean(value)
    except ValueError:return None
    s=re.sub(r'\s*,\s*',' ',s)
    m=re.fullmatch(r'(.+?)\s+([A-Za-z]{2})\s+(\d{5})(?:-(\d{4}))?',s)
    if not m or m[2].upper() not in STATES:return None
    body,state,z,plus=m.groups()
    # Split only where an explicit recognized suffix ends the street.
    tokens=body.split()
    if len(tokens)<4 or not re.fullmatch(r'\d+[A-Za-z]?',tokens[0]):return None
    matches=[i for i in range(2,len(tokens)-1) if tokens[i].rstrip('.').casefold() in SUFFIX_LOOKUP]
    if len(matches)!=1:return None
    i=matches[0]
    street=' '.join(tokens[:i]);suffix=SUFFIX_LOOKUP[tokens[i].rstrip('.').casefold()]
    remainder=' '.join(tokens[i+1:])
    u=re.match(r'(?i)^(?:(apt\.?|apartment|unit|suite|ste\.?)\s*#?\s*|(#)\s*)([A-Za-z0-9]+(?:-[A-Za-z0-9]+)?)\s+(.+)$',remainder)
    unit_kind=unit=None
    city=remainder
    if u:
        label=(u[1] or u[2]).rstrip('.').casefold()
        unit_kind='suite' if label in ('suite','ste') else 'unit'
        unit=u[3];city=u[4]
    if not re.fullmatch(r"[^\W\d_]+(?:[ .'\-’][^\W\d_]+)*",city,re.UNICODE):return None
    return street,suffix,unit_kind,unit,city,state.upper(),z,plus

def canonical(value):
    parsed=parse(value)
    if parsed is None:return 'raw:'+ ' '.join(unicodedata.normalize('NFKC',value).casefold().split())
    street,suffix,kind,unit,city,state,z,plus=parsed
    # Preserve exact unit, street number, state, ZIP and any supplied ZIP+4.
    return 'us:'+'|'.join(x.casefold() for x in (street,suffix,kind or '',unit or '',city,state,z,plus or ''))

def variants(value):
    try:base=clean(value)
    except ValueError:return ()
    result=[base]
    parsed=parse(base)
    if parsed:
        street,suffix,kind,unit,city,state,z,plus=parsed
        postal=z+('-'+plus if plus else '')
        tail=f'{city}, {state} {postal}'
        short=street+' '+SUFFIXES[suffix]
        long=street+' '+suffix.title()
        if kind=='unit':
            forms=[short+' Apt '+unit,short+' Apt. '+unit,short+' Apartment '+unit,short+' Unit '+unit,short+' #'+unit,long+' Apt '+unit]
        elif kind=='suite':
            forms=[short+' Ste '+unit,short+' Suite '+unit,long+' Suite '+unit]
        else:forms=[short,long]
        result.extend(f'{f}, {tail}' for f in forms)
        result.append(f'{forms[0]} {city} {state} {postal}')
        if plus:result.append(f'{forms[0]}, {city}, {state} {z}')
    seen=set();unique=[]
    for v in result:
        k=v.casefold()
        if k not in seen:seen.add(k);unique.append(v)
    return tuple(unique[:MAX_SEARCH_ADDRESSES])

def suggestions(profile):
    if profile.get('authorization')!='self':raise ValueError('Active self profile required')
    values=profile['attributes'].get('addresses',[])
    if isinstance(values,str):values=[values]
    # Fairly allocate suggestions across saved addresses, canonical forms first.
    groups=[variants(v) for v in values]
    result=[];seen=set()
    for i in range(MAX_SEARCH_ADDRESSES):
        for group in groups:
            if i<len(group) and group[i].casefold() not in seen:
                result.append(group[i]);seen.add(group[i].casefold())
                if len(result)==MAX_SEARCH_ADDRESSES:return tuple(result)
    return tuple(result)

def clause(profile,approved):
    if not isinstance(approved,(tuple,list)) or not 1<=len(approved)<=MAX_SEARCH_ADDRESSES:
        raise ValueError('Select approved addresses')
    allowed=suggestions(profile)
    if len(set(approved))!=len(approved) or any(v not in allowed for v in approved):
        raise ValueError('Address variants changed or were not approved')
    quoted=['"'+v+'"' for v in approved]
    return quoted[0] if len(quoted)==1 else '('+' OR '.join(quoted)+')'
