"""Bounded local name suggestions for explicitly approved browser searches."""
import unicodedata

MAX_NAMES=8

def clean(value):
    if not isinstance(value,str) or not value.strip() or len(value)>200:
        raise ValueError('Invalid search name')
    if any(not c.isprintable() or (not c.isalpha() and not unicodedata.category(c).startswith('M') and c not in " .-'’") for c in value):
        raise ValueError('Search names must contain letters and ordinary name punctuation')
    value=' '.join(value.split())
    if not any(c.isalpha() for c in value):raise ValueError('Invalid search name')
    return value

def suggestions(profile):
    if profile.get('authorization')!='self':raise ValueError('Active self profile required')
    attrs=profile['attributes']
    name=attrs.get('legal_name')
    if isinstance(name,list):name=name[0] if name else ''
    name=clean(name)
    parts=name.split()
    result=[name]
    # Do not infer compound family names, suffixes, or nicknames.
    if len(parts)==3 and parts[-1].rstrip('.').casefold() not in {'jr','sr','ii','iii','iv','v'}:
        result.extend([parts[0]+' '+parts[-1],parts[0]+' '+parts[1][0]+'. '+parts[-1],parts[0]+' '+parts[1][0]+' '+parts[-1]])
    aliases=attrs.get('aliases',[])
    if isinstance(aliases,str):aliases=[aliases]
    for a in aliases:result.append(clean(a))
    seen=set();unique=[]
    for item in result:
        k=item.casefold()
        if k not in seen:seen.add(k);unique.append(item)
    if len(unique)>MAX_NAMES:raise ValueError('At most eight distinct search names; reduce aliases')
    return tuple(unique)

def clause(profile,approved):
    if not isinstance(approved,(tuple,list)) or not approved or len(approved)>MAX_NAMES:
        raise ValueError('Select approved search names')
    allowed=suggestions(profile)
    if len(set(approved))!=len(approved) or any(n not in allowed for n in approved):
        raise ValueError('Search names changed or were not approved')
    quoted=['"'+n+'"' for n in approved]
    return quoted[0] if len(quoted)==1 else '('+' OR '.join(quoted)+')'
