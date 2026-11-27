# -*- coding: utf-8 -*-
from __future__ import unicode_literals

import os
from contextlib import contextmanager

import pymysql


def settings():
    return {
        'host': os.getenv('CYCLE_MYSQL_HOST', os.getenv('FRED_MYSQL_HOST', '127.0.0.1')),
        'port': int(os.getenv('CYCLE_MYSQL_PORT', os.getenv('FRED_MYSQL_PORT', '3306'))),
        'user': os.getenv('CYCLE_MYSQL_USER', os.getenv('FRED_MYSQL_USER', 'root')),
        'password': os.getenv('CYCLE_MYSQL_PASSWORD', os.getenv('FRED_MYSQL_PASSWORD', '123456')),
        'database': os.getenv('CYCLE_MYSQL_DATABASE', os.getenv('FRED_MYSQL_DBNAME', 'macro_data')),
        'charset': 'utf8mb4',
        'cursorclass': pymysql.cursors.DictCursor,
        'autocommit': True,
    }


@contextmanager
def connection():
    conn = pymysql.connect(**settings())
    try:
        yield conn
    finally:
        conn.close()


def fetch_all(sql, args=None):
    with connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(sql, args or ())
            return cursor.fetchall()


def fetch_one(sql, args=None):
    rows = fetch_all(sql, args)
    return rows[0] if rows else None


def execute(sql, args=None):
    with connection() as conn:
        with conn.cursor() as cursor:
            return cursor.execute(sql, args or ())
