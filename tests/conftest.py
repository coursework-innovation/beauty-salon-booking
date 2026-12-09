import sys
from unittest.mock import MagicMock

try:
    import psycopg2
except ImportError:
    mock_pg = MagicMock()
    mock_pg.IntegrityError = type("IntegrityError", (Exception,), {})
    sys.modules["psycopg2"] = mock_pg
    sys.modules["psycopg2.extras"] = MagicMock()
