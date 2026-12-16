#
# Copyright (c) 2024-2026, Daily
#
# SPDX-License-Identifier: BSD 2-Clause License
#

import argparse
import importlib.util
import os
import unittest
from unittest.mock import patch

_RUNNER_DEPS = ("fastapi", "uvicorn", "dotenv")
_MISSING_RUNNER_DEPS = [name for name in _RUNNER_DEPS if importlib.util.find_spec(name) is None]


def _args(port: int = 7860) -> argparse.Namespace:
    # Unknown transport skips route setup so the test only exercises CORS.
    return argparse.Namespace(transport="none", host="localhost", port=port, whatsapp=False)


@unittest.skipIf(_MISSING_RUNNER_DEPS, "runner dependencies are not installed")
class TestRunnerCors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from pipecat.runner.run import _cors_middleware_kwargs, _create_server_app

        cls.cors_kwargs = staticmethod(_cors_middleware_kwargs)
        cls.create_app = staticmethod(_create_server_app)

    def test_default_origins_are_localhost(self):
        """Default CORS allows only the local runner and keeps credentials."""
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PIPECAT_CORS_ORIGINS", None)
            settings = self.cors_kwargs(_args())

        self.assertEqual(
            settings["allow_origins"],
            ["http://localhost:7860", "http://127.0.0.1:7860"],
        )
        self.assertTrue(settings["allow_credentials"])

    def test_env_origins_keep_credentials(self):
        """An explicit origin list from the environment keeps credentials enabled."""
        with patch.dict(
            os.environ,
            {"PIPECAT_CORS_ORIGINS": "https://app.example.com, http://localhost:3000"},
        ):
            settings = self.cors_kwargs(_args())

        self.assertEqual(
            settings["allow_origins"],
            ["https://app.example.com", "http://localhost:3000"],
        )
        self.assertTrue(settings["allow_credentials"])

    def test_wildcard_disables_credentials(self):
        """A wildcard origin is never combined with credentialed CORS."""
        with patch.dict(os.environ, {"PIPECAT_CORS_ORIGINS": "*"}):
            settings = self.cors_kwargs(_args())

        self.assertEqual(settings["allow_origins"], ["*"])
        self.assertFalse(settings["allow_credentials"])

    def test_app_middleware_uses_restricted_origins(self):
        """The FastAPI app does not install credentialed wildcard CORS."""
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PIPECAT_CORS_ORIGINS", None)
            app = self.create_app(_args(port=8000))

        cors = next(m for m in app.user_middleware if m.cls.__name__ == "CORSMiddleware")
        self.assertEqual(
            cors.kwargs["allow_origins"],
            ["http://localhost:8000", "http://127.0.0.1:8000"],
        )
        self.assertTrue(cors.kwargs["allow_credentials"])
