import socket
import unittest
from unittest.mock import patch,MagicMock
from privacy_guardian.registry import Broker
from privacy_guardian.verification_transport import resolve_target,head_once,PinnedHTTPS,public_ipv4

class TransportTests(unittest.TestCase):
    def setUp(self):
        self.b=Broker('fixture','Synthetic','fixture.invalid','people_search')
        self.url='https://fixture.invalid/record'
        self.hosts=('fixture.invalid',)
    def resolver(self,*addresses):
        return lambda *args:[(socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_TCP,'',(a,443)) for a in addresses]
    def test_public_resolution_and_mixed_denial(self):
        self.assertEqual(resolve_target(self.url,self.b,self.hosts,resolver=self.resolver('8.8.8.8')),('fixture.invalid','/record','8.8.8.8'))
        for addr in ('127.0.0.1','10.0.0.1','169.254.169.254','100.64.0.1','224.0.0.1','0.0.0.0','192.0.2.1','::1'):
            with self.subTest(addr=addr),self.assertRaises(ValueError):
                resolve_target(self.url,self.b,self.hosts,resolver=self.resolver('8.8.8.8',addr))
    def test_target_restrictions(self):
        for url in ('http://fixture.invalid/record','https://fixture.invalid:444/record','https://other.fixture.invalid/record','https://fixture.invalid/record?x=1','https://fixture.invalid/'):
            with self.subTest(url=url),self.assertRaises(ValueError):
                resolve_target(url,self.b,self.hosts,resolver=lambda *a:self.fail('Unexpected DNS'))
    def test_pinned_socket_and_tls_hostname(self):
        with patch('privacy_guardian.verification_transport.socket.socket') as sock,patch('privacy_guardian.verification_transport.ssl.create_default_context') as ctx:
            conn=PinnedHTTPS('fixture.invalid','8.8.8.8')
            conn.connect()
            sock.return_value.connect.assert_called_once_with(('8.8.8.8',443))
            ctx.return_value.wrap_socket.assert_called_once_with(sock.return_value,server_hostname='fixture.invalid')
    def test_single_head_no_redirect_or_body(self):
        guard=MagicMock()
        with patch('privacy_guardian.verification_transport.PinnedHTTPS') as cls:
            conn=cls.return_value;response=conn.getresponse.return_value
            response.status=302
            self.assertEqual(head_once(self.url,self.b,self.hosts,guard=guard,resolver=self.resolver('8.8.8.8')),302)
            cls.assert_called_once_with('fixture.invalid','8.8.8.8')
            conn.request.assert_called_once()
            self.assertEqual(conn.request.call_args.args,('HEAD','/record'))
            response.read.assert_not_called()
            conn.close.assert_called_once()
            self.assertEqual(guard.call_count,3)
    def test_revocation_after_connect_prevents_http_request(self):
        guard=MagicMock(side_effect=[None,None,ValueError('revoked')])
        with patch('privacy_guardian.verification_transport.PinnedHTTPS') as cls:
            with self.assertRaises(ValueError):
                head_once(self.url,self.b,self.hosts,guard=guard,resolver=self.resolver('8.8.8.8'))
            cls.return_value.request.assert_not_called()
            cls.return_value.close.assert_called_once()
