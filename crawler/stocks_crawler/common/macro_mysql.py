# -*- coding: utf-8 -*-
"""Central MySQL configuration for Atlas macro-data spiders.

Credentials are intentionally kept outside Git. Resolution order:
1. FRED_MYSQL_* environment variables (kept for backward compatibility);
2. a client option file, defaulting to ~/.my-macro.cnf;
3. remote Atlas database defaults for non-secret fields.
"""
from __future__ import unicode_literals

import os
try:
    import configparser
except ImportError:  # pragma: no cover - Python 2 compatibility
    import ConfigParser as configparser


DEFAULT_HOST = "150.109.159.37"
DEFAULT_PORT = 3306
DEFAULT_DATABASE = "macro_data"
DEFAULT_USER = "macro_user"
DEFAULT_OPTION_FILE = os.path.expanduser("~/.my-macro.cnf")


def _option_file_values(path):
    values = {}
    if not path or not os.path.isfile(path):
        return values
    parser = configparser.RawConfigParser()
    try:
        parser.read(path)
        if parser.has_section("client"):
            for key in ("host", "port", "user", "password", "database"):
                if parser.has_option("client", key):
                    values[key] = parser.get("client", key)
    except (configparser.Error, OSError, IOError):
        return {}
    return values


def mysql_settings():
    option_file = os.getenv("MACRO_MYSQL_CNF", DEFAULT_OPTION_FILE)
    saved = _option_file_values(os.path.expanduser(option_file))
    password = os.getenv("FRED_MYSQL_PASSWORD", saved.get("password", ""))
    if not password:
        raise ValueError(
            "MySQL password is required; set FRED_MYSQL_PASSWORD or create %s"
            % option_file
        )
    return {
        "MYSQL_HOST": os.getenv("FRED_MYSQL_HOST", saved.get("host", DEFAULT_HOST)),
        "MYSQL_DBNAME": os.getenv(
            "FRED_MYSQL_DBNAME", saved.get("database", DEFAULT_DATABASE)
        ),
        "MYSQL_PORT": int(
            os.getenv("FRED_MYSQL_PORT", saved.get("port", str(DEFAULT_PORT)))
        ),
        "MYSQL_USER": os.getenv("FRED_MYSQL_USER", saved.get("user", DEFAULT_USER)),
        "MYSQL_PASSWORD": password,
    }
