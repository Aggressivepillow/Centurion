import asyncio
import unittest
from privacy_guardian.lab_body_guard import BodyGuard

class BodyGuardTests(unittest.IsolatedAsyncioTestCase):
    async def call(self,headers,chunks,*,timeout=.1):
        seen=[];sent=[]
        async def inner(scope,receive,send):
            seen.append((await receive())['body'])
            await send({'type':'http.response.start','status':200,'headers':[]})
            await send({'type':'http.response.body','body':b'ok'})
        async def receive():
            if chunks:return chunks.pop(0)
            await asyncio.sleep(1)
            return {'type':'http.disconnect'}
        async def send(msg):sent.append(msg)
        scope={'type':'http','method':'POST','headers':headers}
        await BodyGuard(inner,limit=8,timeout=timeout)(scope,receive,send)
        return sent[0]['status'],seen
    async def test_bounded_replay(self):
        self.assertEqual(await self.call([(b'content-length',b'4')],[{'type':'http.request','body':b'ab','more_body':True},{'type':'http.request','body':b'cd'}]),(200,[b'abcd']))
    async def test_wrong_length_and_overflow(self):
        for size,body in [(2,b'abc'),(4,b'abc'),(9,b'123456789')]:
            self.assertEqual(await self.call([(b'content-length',str(size).encode())],[{'type':'http.request','body':body}]),(413,[]))
    async def test_ambiguous_framing(self):
        for headers in ([],[(b'content-length',b'0')]*2,[(b'content-length',b'0'),(b'transfer-encoding',b'chunked')]):
            self.assertEqual(await self.call(headers,[]),(413,[]))
    async def test_timeout_and_disconnect(self):
        self.assertEqual(await self.call([(b'content-length',b'1')],[],timeout=.01),(408,[]))
        self.assertEqual(await self.call([(b'content-length',b'1')],[{'type':'http.disconnect'}]),(413,[]))
