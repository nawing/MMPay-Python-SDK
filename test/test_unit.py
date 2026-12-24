"""Offline tests: PYTHONPATH=. python3 test/test_unit.py"""
import json
import unittest
from unittest import mock

from mmpay import MMPaySDK

OPTIONS = {'appId': 'MM1', 'publishableKey': 'pk_test_1', 'secretKey': 'sk_test_secret', 'apiBaseUrl': 'http://127.0.0.1:8799'}
QUERY = {'mmpay_mode': 'subscribe', 'mmpay_verify_token': 'my-verify-token', 'mmpay_challenge': 'abc123'}


class SdkTest(unittest.TestCase):
    def setUp(self):
        self.sdk = MMPaySDK(OPTIONS)

    def test_body_matches_json_stringify(self):
        body = {'amount': 5000.0, 'half': 1500.5, 'customMessage': 'မြန်မာ & <b> /', 'items': [{'amount': 1000.0, 'quantity': 1}]}
        self.assertEqual(
            self.sdk._json_stringify(body),
            '{"amount":5000,"half":1500.5,"customMessage":"မြန်မာ & <b> /","items":[{"amount":1000,"quantity":1}]}')

    def test_each_payment_uses_its_own_token(self):
        def post(url, data, headers, timeout):
            response = mock.Mock()
            order = json.loads(data)['orderId']
            response.json.return_value = {'token': 'token-' + order} if url.endswith('handshake') else dict(headers)
            self.sdk._btoken = 'token-of-another-payment'
            return response
        with mock.patch('mmpay.client.requests.post', side_effect=post):
            self.assertEqual(self.sdk.pay({'orderId': 'A', 'amount': 1000})['X-Mmpay-Btoken'], 'token-A')

    def test_listen_emits_only_verified_events(self):
        events = []
        self.sdk.on_tx_success(lambda tx: events.append(('success', tx['orderId'])))
        self.sdk.on_heartbeat(lambda tx: events.append(('heartbeat', tx['orderId'])))
        self.sdk.on('error', lambda error: events.append(('error', str(error))))
        payload = '{"orderId":"A","status":"SUCCESS","condition":"PRISTINE"}'
        touched = payload.replace('PRISTINE', 'TOUCHED')
        self.sdk.listen(payload, '1', self.sdk._generate_signature(payload, '1'))
        self.sdk.listen(touched, '1', self.sdk._generate_signature(touched, '1'))
        self.sdk.listen(payload, '1', 'wrong')
        self.assertEqual(events, [('success', 'A'), ('heartbeat', 'A'), ('error', 'Signature verification failed')])

    def test_verify_webhook(self):
        self.assertEqual(self.sdk.verify_webhook(QUERY, 'my-verify-token'), 'abc123')
        for bad in ({}, {**QUERY, 'mmpay_mode': 'x'}, {**QUERY, 'mmpay_verify_token': 'wrong'}, {**QUERY, 'mmpay_challenge': ''}):
            self.assertIsNone(self.sdk.verify_webhook(bad, 'my-verify-token'))
        with self.assertRaises(ValueError):
            self.sdk.verify_webhook({**QUERY, 'mmpay_verify_token': ''}, '')


if __name__ == '__main__':
    unittest.main()
