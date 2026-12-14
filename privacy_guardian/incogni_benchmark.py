"""Incogni PDF benchmark gaps, unverified metadata only; no external actions."""
import hashlib

SOURCE='https://blog.incogni.com/data-brokers-incogni-covers/'
REFERENCE_SHA256='b3af7a5a1f8975f120a0f528d8cb3d41d34fd14dda3fe54189f259df30e69c69'
DOMAINS=(
    'academixdirect.com',
    'alabamapeoplerecords.org',
    'alaskapeoplerecords.org',
    'arizonapeoplerecords.org',
    'arkansaspeoplerecords.org',
    'blisspointmedia.com',
    'californiapeoplerecords.org',
    'clustal.org',
    'coloradopeoplerecords.org',
    'connecticutpeoplerecords.org',
    'criminalpages.com',
    'floridapeoplerecords.org',
    'freebackgroundcheck.org',
    'georgiapeoplerecords.org',
    'hawaiipeoplerecords.org',
    'idahopeoplerecords.org',
    'idstrong.com',
    'illinoispeoplerecords.org',
    'indianapeoplerecords.org',
    'iowapeoplerecords.org',
    'kansaspeoplerecords.org',
    'kentuckypeoplerecords.org',
    'keywordconnects.com',
    'listmatch.co',
    'littlebrookmedia.com',
    'louisianapeoplerecords.org',
    'mailinglists.com',
    'mainepeoplerecords.org',
    'massachusetsscourtrecords.us',
    'massachusettspeoplerecords.org',
    'menstoppingviolence.org',
    'michiganpeoplerecords.org',
    'minnesotapeoplerecords.org',
    'mississippipeoplerecords.org',
    'missouripeoplerecords.org',
    'montanapeoplerecords.org',
    'namesandfacts.com',
    'nebraskapeoplerecords.org',
    'nevadapeoplerecords.org',
    'newhampshirepeoplerecords.org',
    'newjerseypeoplerecords.org',
    'newmexicopeoplerecords.org',
    'northdakotapeoplerecords.org',
    'ohiopeoplerecords.org',
    'oklahomapeoplerecords.org',
    'oregonpeoplerecords.org',
    'ourstates.org',
    'pennsylvaniapeoplerecords.org',
    'purecars.com',
    'reunion.com',
    'rhodeislandpeoplerecords.org',
    'shopalyst.com',
    'southcarolinapeoplerecords.org',
    'southdakotapeoplerecords.org',
    'tennesseepeoplerecords.org',
    'texaspeoplerecords.org',
    'utahpeoplerecords.org',
    'vermontpeoplerecords.org',
    'virginiapeoplerecords.org',
    'westvirginiapeoplerecords.org',
    'wisconsinpeoplerecords.org',
    'wyomingpeoplerecords.org',
    'yasni.de',
)

def import_benchmark_gaps(registry):
    known={b.domain.removeprefix('www.') for b in registry.list()}
    rows=[]
    for domain in DOMAINS:
        if domain in known:continue
        key=hashlib.sha256(domain.encode('ascii')).hexdigest()[:24]
        rows.append({'id':'research-incogni-'+key,'name':domain,'domain':domain,'category':'Unclassified research'})
        known.add(domain)
    return registry.import_candidates(rows)
