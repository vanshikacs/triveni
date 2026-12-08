import io
import json
import os
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from server import whatsapp_config as config


class WhatsAppConfigTests(unittest.TestCase):
    def setUp(self):
        self.env = {
            "TWILIO_ACCOUNT_SID": "AC" + "a" * 32,
            "TWILIO_AUTH_TOKEN": "private-test-token",
            "TWILIO_WHATSAPP_FROM": "whatsapp:+12025550101",
            "TRIVENI_WHATSAPP_MODE": "sandbox",
            "TRIVENI_CHANNEL_SECRET": "private-test-key-" * 2,
            "PUBLIC_BASE_URL": "https://portal.example",
        }

    def test_each_required_group_blocks_independently(self):
        for key in self.env:
            for value, expected in [(None, "missing"), (" \t", "empty")]:
                with self.subTest(key=key, expected=expected):
                    env = self.env.copy()
                    if value is None:
                        del env[key]
                    else:
                        env[key] = value
                    report = config.diagnosis(env)
                    self.assertEqual(report["mode"], "unconfigured")
                    self.assertEqual(report["settings"][key], expected)
                    self.assertEqual(len(report["blockers"]), 1)

    def test_invalid_configuration(self):
        for key, value in {
            "TWILIO_ACCOUNT_SID": "wrong",
            "TWILIO_AUTH_TOKEN": " padded-token",
            "TWILIO_WHATSAPP_FROM": "missing-country-code",
            "TRIVENI_CHANNEL_SECRET": "short",
            "TRIVENI_WHATSAPP_MODE": "test",
            "PUBLIC_BASE_URL": "https://",
        }.items():
            with self.subTest(key=key):
                report = config.diagnosis(self.env | {key: value})
                self.assertEqual(report["settings"][key], "invalid")
                self.assertEqual(report["blockers"], [key])
                self.assertEqual(report["mode"], "unconfigured")

    def test_whitespace_aliases_modes_and_precedence(self):
        env = self.env | {
            "TWILIO_WHATSAPP_FROM": "  ", "TWILIO_WHATSAPP_NUMBER": " +12025550109 ",
            "PUBLIC_BASE_URL": "\t", "TRIVENI_PUBLIC_ORIGIN": " HTTPS://portal.example/ ",
            "TRIVENI_WHATSAPP_MODE": " Sandbox ",
        }
        report = config.diagnosis(env)
        self.assertEqual((report["mode"], report["blockers"]), ("sandbox", []))
        self.assertEqual(report["sender_source"], "TWILIO_WHATSAPP_NUMBER")
        self.assertEqual(report["origin_source"], "TRIVENI_PUBLIC_ORIGIN")
        self.assertEqual(config.configured_sender(env), "whatsapp:+12025550109")
        self.assertEqual(config.origin(env), "https://portal.example")
        self.assertEqual(config.diagnosis(env | {"TRIVENI_WHATSAPP_MODE": "production"})["mode"], "production")
        bad = env | {"TWILIO_WHATSAPP_FROM": "incorrect", "PUBLIC_BASE_URL": "http://portal.example"}
        self.assertCountEqual(config.diagnosis(bad)["blockers"], ["TWILIO_WHATSAPP_FROM", "PUBLIC_BASE_URL"])

    def test_railway_domain_fallback_matches_explicit_https_origin(self):
        env = self.env | {"RAILWAY_PUBLIC_DOMAIN": "triveni.example", "RAILWAY_ENVIRONMENT_ID": "test-env"}
        self.assertEqual(config.origin(env), "https://portal.example")
        del env["PUBLIC_BASE_URL"]
        self.assertEqual(config.diagnosis(env)["mode"], "sandbox")
        self.assertEqual(config.origin(env), "https://triveni.example")
        for value in ("https://triveni.example", "triveni.example/path", "invalid domain", ""):
            self.assertEqual(config.diagnosis(env | {"RAILWAY_PUBLIC_DOMAIN": value})["mode"], "unconfigured")
        del env["RAILWAY_ENVIRONMENT_ID"]
        self.assertEqual(config.origin(env), "")
        self.assertEqual(config.diagnosis(env)["mode"], "unconfigured")

    def test_callback_origin_has_only_https_authority(self):
        for value in ("http://portal.example", "https://a:b@portal.example", "https://portal.example/hook",
                      "https://portal.example?key", "https://portal.example#messages",
                      "https://portal.example:99999", "https://bad host"):
            with self.subTest(value=value):
                self.assertEqual(config.https_origin(value), "")
        self.assertEqual(config.https_origin("https://portal.example:8443/"), "https://portal.example:8443")

    def test_diagnostic_only_emits_allowlisted_values(self):
        env = self.env | {"TRIVENI_WHATSAPP_SANDBOX_JOIN": "private join phrase",
                          "RAILWAY_GIT_COMMIT_SHA": "private unexpected metadata"}
        for bad, code in [(False, 0), (True, 1)]:
            if bad:
                env["TRIVENI_WHATSAPP_MODE"] = "private invalid mode"
            output = io.StringIO()
            with patch.dict(os.environ, env, clear=True), patch("sys.argv", ["diagnostic"]), redirect_stdout(output):
                self.assertEqual(config.main(), code)
            report = json.loads(output.getvalue())
            self.assertEqual(report["optional"]["TRIVENI_WHATSAPP_SANDBOX_JOIN"], "present")
            for key, value in env.items():
                if key != "TRIVENI_WHATSAPP_MODE" or bad:
                    self.assertNotIn(value, output.getvalue())
