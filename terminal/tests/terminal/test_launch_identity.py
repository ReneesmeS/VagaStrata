"""An owned server attests the bytes and arguments it actually received."""

import unittest

from serve.launch_identity import attestation


class LaunchIdentityTests(unittest.TestCase):
    def test_attestation_changes_with_source_args_and_key(self):
        key = bytes(range(32))
        cfg = b'{"api_key":"a private setting","model_name":"fake"}'
        args = ["--config", "/tmp/run.json", "--parallel", "4"]
        value = attestation(key, cfg, args)
        self.assertEqual(len(value), 64)
        self.assertEqual(value, attestation(key, cfg, args))
        self.assertNotEqual(value, attestation(key, cfg + b" ", args))
        self.assertNotEqual(value, attestation(key, cfg, [*args, "--batch-telemetry"]))
        self.assertNotEqual(value, attestation(bytes(reversed(key)), cfg, args))
        self.assertNotIn("private", value)


if __name__ == "__main__":
    unittest.main()
