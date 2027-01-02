import unittest

from app.services.audit.integrity import (
    evidence_digest,
    verify_integrity,
)


class EvidenceTests(unittest.TestCase):

    def test_sha256_known_vector(self):
        self.assertEqual(
            evidence_digest(b"abc"),
            "ba7816bf8f01cfea414140de5dae2223"
            "b00361a396177a9cb410ff61f20015ad",
        )

    def test_original_evidence(self):
        content = b"Original emissions evidence"
        self.assertTrue(
            verify_integrity(content, evidence_digest(content))
        )

    def test_tampered_evidence(self):
        original = b"Reported emissions: 500 kg"
        modified = b"Reported emissions: 350 kg"

        self.assertFalse(
            verify_integrity(
                modified,
                evidence_digest(original),
            )
        )

    def test_empty_evidence(self):
        with self.assertRaises(ValueError):
            evidence_digest(b"")

    def test_binary_evidence(self):
        content = bytes(range(256))
        self.assertTrue(
            verify_integrity(content, evidence_digest(content))
        )


if __name__ == "__main__":
    unittest.main()
