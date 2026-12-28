"""Settings of the tests: development ones, whatever backend/.env says about the environment.

The database still comes from the ``MAINT_DB_*`` variables; Django creates a separate one,
named ``test_`` and the name of the real one.
"""

import os

os.environ["MAINT_ENVIRONMENT"] = "development"

from config.settings import *  # noqa: F403

# Slow hashing protects real passwords; here it only makes the tests slow.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
