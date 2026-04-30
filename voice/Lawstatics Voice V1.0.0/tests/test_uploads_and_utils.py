import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps"))

from api.config import settings
from api.utils import sign_payload, verify_payload


class UploadsAndUtilsTests(unittest.TestCase):
    def test_signed_payload_round_trip(self) -> None:
        token = sign_payload(settings.signing_secret, {"call_id": "call_123", "issued_at": "now"})
        payload = verify_payload(settings.signing_secret, token)
        self.assertEqual(payload["call_id"], "call_123")

    def test_invalid_signature_raises(self) -> None:
        token = sign_payload(settings.signing_secret, {"call_id": "call_123", "issued_at": "now"})
        with self.assertRaises(ValueError):
            verify_payload("different-secret", token)


if __name__ == "__main__":
    unittest.main()
