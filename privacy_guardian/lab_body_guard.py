"""Bound actual ASGI request bodies before dispatch. Synthetic local API only."""
import asyncio
from starlette.responses import JSONResponse

class BodyGuard:
    def __init__(self,app,*,limit=8192,timeout=5):
        self.app=app;self.limit=limit;self.timeout=timeout
    async def __call__(self,scope,receive,send):
        if scope['type']!='http' or scope['method'] not in ('POST','PUT'):
            return await self.app(scope,receive,send)
        async def reject(status):
            response=JSONResponse({'detail':'Request body rejected'},status_code=status,headers={
                'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
                'Content-Security-Policy':"default-src 'none'; frame-ancestors 'none'",
                'Referrer-Policy':'no-referrer','Cross-Origin-Resource-Policy':'same-origin'})
            await response(scope,receive,send)
        lengths=[v for k,v in scope['headers'] if k.lower()==b'content-length']
        if len(lengths)!=1 or any(k.lower()==b'transfer-encoding' for k,v in scope['headers']):
            return await reject(413)
        raw=lengths[0]
        if not raw.isdigit() or len(raw)>5 or int(raw)>self.limit:
            return await reject(413)
        expected=int(raw)
        body=bytearray()
        async def collect():
            while True:
                msg=await receive()
                if msg['type']!='http.request':return False
                chunk=msg.get('body',b'')
                if len(body)+len(chunk)>expected or len(body)+len(chunk)>self.limit:return False
                body.extend(chunk)
                if not msg.get('more_body',False):return len(body)==expected
        try:valid=await asyncio.wait_for(collect(),timeout=self.timeout)
        except asyncio.TimeoutError:return await reject(408)
        if not valid:return await reject(413)
        delivered=False
        async def replay():
            nonlocal delivered
            if not delivered:
                delivered=True
                return {'type':'http.request','body':bytes(body),'more_body':False}
            return await receive()
        await self.app(scope,replay,send)
