import os
import shutil
import struct
import tempfile
import unittest

from hex_engine import HexHeader, EncryptionManager
from hex_file_mgmt import VaultManager


class TestHexHeader(unittest.TestCase):
    """Tests Section 2.1.3 & Table 4: 114-byte binary header packing and unpacking."""

    def test_header_pack_unpack_roundtrip(self):
        header = HexHeader()
        fake_enc_dek = os.urandom(48)
        fake_checksum = os.urandom(32)

        packed = header.pack(HexHeader.ALGO_AES, fake_enc_dek, fake_checksum)
        self.assertEqual(len(packed), 114)
        self.assertTrue(packed.startswith(b"HEXC"))

        unpacked = HexHeader.unpack(packed)
        self.assertIsInstance(unpacked, dict)
        self.assertEqual(unpacked["algo_id"], HexHeader.ALGO_AES)
        self.assertEqual(unpacked["salt"], header.salt)
        self.assertEqual(unpacked["iv"], header.iv)
        self.assertEqual(unpacked["stored_checksum"], fake_checksum)

    def test_header_rejects_invalid_magic_or_short_bytes(self):
        with self.assertRaises(ValueError):
            HexHeader.unpack(b"BAD!" + b"\x00" * 110)

        with self.assertRaises((ValueError, struct.error)):
            HexHeader.unpack(b"HEXC\x01\x00")


class TestEncryptionManager(unittest.TestCase):
    """Tests FR-05 through FR-10, NFR-02, NFR-05, NFR-06, NFR-07, and Section 6.3."""

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.engine = EncryptionManager()
        self.pin = "1234"
        self.wrong_pin = "9999"

        # 200 KB payload (>3 chunks at 64 KB each) to verify chunked streaming
        self.payload = os.urandom(200 * 1024)
        self.src_path = os.path.join(self.tmpdir.name, "secret.bin")
        with open(self.src_path, "wb") as f:
            f.write(self.payload)

    def tearDown(self):
        self.tmpdir.cleanup()

    def _flip_byte(self, filepath: str, offset: int):
        """Binary tamper-simulation helper (Section 6.3)."""
        with open(filepath, "r+b") as f:
            f.seek(offset)
            b = f.read(1)
            f.seek(offset)
            f.write(bytes([b[0] ^ 0xFF]))

    def _encrypt_helper(self, src: str, algo_id: int) -> str:
        res = self.engine.encrypt_file(src, self.pin, algo_id)
        if isinstance(res, tuple) and os.path.exists(str(res[1])):
            return res[1]
        if isinstance(res, str) and os.path.exists(res):
            return res
        return src + ".hxc"

    def test_aes_256_ctr_roundtrip(self):
        """TC-03 & FR-07: Single-file AES-256-CTR encryption & decryption."""
        enc_path = self._encrypt_helper(self.src_path, HexHeader.ALGO_AES)
        self.assertTrue(os.path.exists(enc_path))

        with open(enc_path, "rb") as f:
            unpacked = HexHeader.unpack(f.read(114))
        self.assertEqual(unpacked["algo_id"], HexHeader.ALGO_AES)

        os.remove(self.src_path)
        status = self.engine.decrypt_file(enc_path, self.pin)
        self.assertEqual(status, "SUCCESS")
        with open(self.src_path, "rb") as f:
            self.assertEqual(f.read(), self.payload)

    def test_chacha20_roundtrip(self):
        """TC-04 & FR-07: Single-file ChaCha20 encryption & decryption."""
        enc_path = self._encrypt_helper(self.src_path, HexHeader.ALGO_CHACHA)
        self.assertTrue(os.path.exists(enc_path))

        with open(enc_path, "rb") as f:
            unpacked = HexHeader.unpack(f.read(114))
        self.assertEqual(unpacked["algo_id"], HexHeader.ALGO_CHACHA)

        os.remove(self.src_path)
        status = self.engine.decrypt_file(enc_path, self.pin)
        self.assertEqual(status, "SUCCESS")
        with open(self.src_path, "rb") as f:
            self.assertEqual(f.read(), self.payload)

    def test_double_encryption_guardrail_magic_bytes(self):
        """TC-05 & FR-12: Rejects files already starting with b'HEXC'."""
        enc_path = self._encrypt_helper(self.src_path, HexHeader.ALGO_AES)
        try:
            res = self.engine.encrypt_file(enc_path, self.pin, HexHeader.ALGO_AES)
            if isinstance(res, tuple):
                self.assertNotEqual(res[0], "SUCCESS")
            elif isinstance(res, str):
                self.assertIn("ERROR", res.upper())
        except Exception:
            pass
        self.assertFalse(os.path.exists(enc_path + ".hxc"))

    def test_keyless_verify_integrity_valid_and_tampered(self):
        """TC-06, TC-07 & FR-10: Keyless SHA-256 verification without KDF."""
        enc_path = self._encrypt_helper(self.src_path, HexHeader.ALGO_AES)

        # Intact file
        res_ok = self.engine.verify_integrity(enc_path)
        self.assertIn("OK", str(res_ok).upper())

        # Flip byte inside ciphertext body (offset 150 > 114)
        self._flip_byte(enc_path, 150)
        res_bad = self.engine.verify_integrity(enc_path)
        self.assertIn("CORRUPTED", str(res_bad).upper())

    def test_wrong_pin_rejected_cleanly(self):
        """TC-09 & FR-08: Wrong PIN rejected during AES-GCM DEK unwrap without creating output."""
        enc_path = self._encrypt_helper(self.src_path, HexHeader.ALGO_AES)
        os.remove(self.src_path)

        status = self.engine.decrypt_file(enc_path, self.wrong_pin)
        self.assertNotEqual(status, "SUCCESS")
        self.assertFalse(os.path.exists(self.src_path))

    def test_tamper_authenticated_header_fields_rejected(self):
        """Section 6.3: Tampering salt (6..21), IV (22..33), wrapped DEK (34..81), or checksum (82..113)."""
        enc_path = self._encrypt_helper(self.src_path, HexHeader.ALGO_AES)

        for field_name, offset in [
            ("SALT", 10),
            ("IV", 25),
            ("ENC_DEK", 50),
            ("CHECKSUM", 95),
        ]:
            base_name = os.path.join(self.tmpdir.name, f"tampered_{field_name}.bin")
            tampered_path = base_name + ".hxc"
            shutil.copyfile(enc_path, tampered_path)
            self._flip_byte(tampered_path, offset)

            with self.subTest(field=field_name, offset=offset):
                status = self.engine.decrypt_file(tampered_path, self.pin)
                self.assertNotEqual(status, "SUCCESS")
                self.assertFalse(os.path.exists(base_name))

    def test_tamper_ciphertext_body_triggers_cleanup(self):
        """TC-09, FR-09 & NFR-07: Corrupted ciphertext deletes partial output file."""
        enc_path = self._encrypt_helper(self.src_path, HexHeader.ALGO_AES)
        os.remove(self.src_path)
        self._flip_byte(enc_path, 200)

        status = self.engine.decrypt_file(enc_path, self.pin)
        self.assertNotEqual(status, "SUCCESS")
        self.assertFalse(os.path.exists(self.src_path))


class TestVaultManager(unittest.TestCase):
    """Tests FR-12, FR-13, FR-14, TC-05, and TC-08."""

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.vault_dir = os.path.join(self.tmpdir.name, "HEX_VAULT")
        self.export_dir = os.path.join(self.tmpdir.name, "HEX_EXPORTS")
        os.makedirs(self.vault_dir, exist_ok=True)
        os.makedirs(self.export_dir, exist_ok=True)

        self.engine = EncryptionManager()
        self.vault = VaultManager()
        self.vault.VAULT_DIR = self.vault_dir
        self.vault.EXPORT_DIR = self.export_dir
        self.pin = "1234"

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_encrypt_and_store_ingests_to_vault_and_deletes_source(self):
        """FR-13 & TC-03: Moves .hxc to HEX_VAULT and removes plaintext source."""
        src = os.path.join(self.tmpdir.name, "notes.txt")
        with open(src, "wb") as f:
            f.write(b"Top secret NUTECH notes")

        res = self.vault.encrypt_and_store(
            src, self.engine, self.pin, HexHeader.ALGO_AES, delete_original=True
        )
        self.assertIn("SUCCESS", str(res).upper())
        self.assertFalse(os.path.exists(src))
        self.assertTrue(os.path.exists(os.path.join(self.vault_dir, "notes.txt.hxc")))

    def test_rejects_file_already_inside_vault(self):
        """FR-12 & TC-05: Rejects paths inside HEX_VAULT."""
        vault_file = os.path.join(self.vault_dir, "inside.txt")
        with open(vault_file, "wb") as f:
            f.write(b"already in vault")

        res = self.vault.encrypt_and_store(
            vault_file, self.engine, self.pin, HexHeader.ALGO_AES
        )
        self.assertIn("ERROR", str(res).upper())

    def test_batch_restore_with_filename_collision_suffixes(self):
        """FR-14 & TC-08: Resolves collisions in HEX_EXPORTS with _1, _2 suffixes."""
        src = os.path.join(self.tmpdir.name, "doc.txt")
        with open(src, "wb") as f:
            f.write(b"Restored content")

        self.vault.encrypt_and_store(
            src, self.engine, self.pin, HexHeader.ALGO_AES, delete_original=True
        )

        # Pre-populate HEX_EXPORTS/doc.txt to force collision suffixing
        existing_export = os.path.join(self.export_dir, "doc.txt")
        with open(existing_export, "wb") as f:
            f.write(b"Pre-existing file")

        results = self.vault.decrypt_vault(self.engine, self.pin, delete_encrypted=True)

        self.assertEqual(results["success"], 1)
        self.assertTrue(os.path.exists(existing_export))
        collided_export = os.path.join(self.export_dir, "doc_1.txt")
        self.assertTrue(os.path.exists(collided_export))
        with open(collided_export, "rb") as f:
            self.assertEqual(f.read(), b"Restored content")
        self.assertFalse(os.path.exists(os.path.join(self.vault_dir, "doc.txt.hxc")))


if __name__ == "__main__":
    unittest.main()