"""Extra Gmail evidence for human review only. Never authorize state changes or link opening."""
import re
from email.utils import parsedate_to_datetime

VENDORS={'noreply@trustsuperset.com':('persistent.id','provider'),
         'privacy@iriworldwide.com':('circana.com','portal')}
HELP='support@privacyhelpsupport.zendesk.com'

def _time(msg):
    try:
        dt=parsedate_to_datetime(str(msg['Date']))
        return dt.timestamp() if dt.tzinfo else None
    except (TypeError,ValueError,OverflowError,OSError):return None

class Routes:
    def __init__(self,domains):
        self.domains=domains
        self.copies={}
        self.batch={}
        self.receipts=[]
        self.generic=[]

    def sent(self,msg,key,address,row):
        # A support reply or a routing inquiry may use a different local part.
        # Only an unambiguous domain can link a separate Sent copy to a request.
        options=self.domains.get(address.split('@')[-1],[])
        if key in self.copies:self.copies[key]=None
        elif len(options)==1:self.copies[key]=(options[0],address)
        if row:self.batch[row['id']]=(row,_time(msg))

    def receipt(self,msg,uid,sender,row=None):
        account=msg.get('X-Zendesk-From-Account-Id')
        at=_time(msg)
        if not account or at is None or str(msg.get('Subject','')).strip().casefold()!='[request received]':return
        if row:self.receipts.append((str(account),at,row['request_id']))
        elif sender==HELP:self.generic.append((str(account),at,uid))

    def probable(self):
        # Require two independently referenced sibling receipts, the same
        # support account, and exactly one unaccounted-for verified send.
        for account,at,uid in self.generic:
            if sum(a==account and abs(t-at)<=60 for a,t,_ in self.generic)!=1:continue
            batch={i:r for i,(r,t) in self.batch.items() if t is not None and 0<=at-t<=60}
            known={i for a,t,i in self.receipts if a==account and abs(t-at)<=60 and i in batch}
            missing=set(batch)-known
            if len(known)<2 or len(missing)!=1 or len({r['profile_id'] for r in batch.values()})!=1:continue
            yield dict(uid=uid,classification='possible_reply',request_id=missing.pop(),
                       review_only=True,route='probable_receipt')

    def extra(self,msg,sender,refs):
        copies=[self.copies[k] for k in refs if k in self.copies]
        if len(copies)==1 and copies[0] and msg.get_content_type()=='multipart/report' and msg.get_param('report-type')=='delivery-status':
            row,address=copies[0]
            return dict(request_id=row['id'],route='report',recipient=address)
        vendor=VENDORS.get(sender)
        if vendor:
            domain,route=vendor
            rows=self.domains.get(domain,[])
            if len(rows)==1:return dict(request_id=rows[0]['id'],route=route)
        if copies and all(copies) and len({r['id'] for r,_ in copies})==1:
            return dict(request_id=copies[0][0]['id'])

def review(message,candidate):
    from .inbox_auto import sender_authenticated
    from email.utils import getaddresses
    route=candidate.get('route')
    senders=getaddresses(message.get_all('From',[]))
    address=senders[0][1].casefold() if len(senders)==1 else ''
    domain=address.split('@')[-1]
    auth=sender_authenticated(message,domain)
    if route=='report':
        for part in message.iter_parts():
            if part.get_content_type()!='message/delivery-status':continue
            for field in part.iter_parts():
                recipient=str(field.get('Final-Recipient','')).partition(';')[2].strip().casefold()
                if recipient!=candidate['recipient']:continue
                if field['Action']=='failed' and str(field['Status']).startswith('5.'):
                    return 'delivery_failure',auth,'owner_bounce',0
                if field['Action']=='delayed':return 'delivery_delay',auth,'owner_delay',0
    if route=='probable_receipt' and address==HELP and (auth or sender_authenticated(message,'zendesk.com')):
        return 'probable_acknowledgment',True,'owner_probable',0
    if route in ('portal','provider') and auth and VENDORS.get(address,('',None))[1]==route:
        part=message.get_body(('plain','html'))
        if part and part.get_content_type() in ('text/plain','text/html') and not part.get_filename():
            text=' '.join(re.sub(r'<[^>]*>',' ',part.get_content()).casefold().split())
            if route=='portal' and 'circana' in text:
                if 'confirm your email' in text:return 'confirmation_requested',True,'owner_confirmation',0
                return 'portal_reply',True,'owner_portal',0
            if route=='provider' and 'persistent.id' in text and 'erasure has been completed' in text:
                return 'possible_provider_claim',True,'owner_provider',0
    return 'unmatched_sender',False,'owner_unauthenticated',0
