import os
import unittest
from unittest.mock import patch


@unittest.skipUnless(os.getenv("KOORDINATOR_TEST_DSN"), "Set KOORDINATOR_TEST_DSN to a disposable database")
class PostgresCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.enterClassContext(patch.dict(os.environ, KOORDINATOR_DSN=os.environ["KOORDINATOR_TEST_DSN"]))
