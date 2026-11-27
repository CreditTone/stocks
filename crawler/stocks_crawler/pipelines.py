# -*- coding: utf-8 -*-
"""MySQL pipeline for direct business-table writes.

Spiders must emit a ``_business`` payload.  No raw landing tables, packaged
transform SQL, stored procedures, or close-spider refreshes are supported.
"""
from __future__ import unicode_literals

import re

import pymysql
from pymysql import cursors
from twisted.enterprise import adbapi

from stocks_crawler.processors.direct import execute_processor

pymysql.install_as_MySQLdb()

_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class MysqlTwistedPipeline(object):
    def __init__(self, dbpool):
        self.dbpool = dbpool

    @classmethod
    def from_settings(cls, settings):
        params = dict(
            host=settings["MYSQL_HOST"], db=settings["MYSQL_DBNAME"],
            port=settings.getint("MYSQL_PORT"), user=settings["MYSQL_USER"],
            passwd=settings["MYSQL_PASSWORD"], charset="utf8mb4",
            cursorclass=cursors.DictCursor, use_unicode=True, cp_reconnect=True,
        )
        return cls(adbapi.ConnectionPool("MySQLdb", **params))

    def process_item(self, item, spider):
        spec = item.get("_business") if isinstance(item, dict) else None
        if not isinstance(spec, dict):
            raise ValueError(
                "spider %s emitted a non-business item; raw/_sql writes are disabled"
                % spider.name
            )
        deferred = self.dbpool.runInteraction(self._write_business, spec)
        deferred.addErrback(self._handle_error, item, spider)
        return deferred.addCallback(lambda ignored: item)

    @classmethod
    def _write_business(cls, cursor, spec):
        processor = spec.get("processor")
        if processor:
            return execute_processor(cursor, processor, spec.get("payload") or {})
        operations = spec.get("operations")
        if operations is None:
            operations = [spec]
        if not isinstance(operations, (list, tuple)) or not operations:
            raise ValueError("_business.operations must be a non-empty list")
        for operation in operations:
            cls._execute_operation(cursor, operation)

    @classmethod
    def _execute_operation(cls, cursor, operation):
        table = cls._identifier(operation.get("table"))
        values = operation.get("values")
        key_fields = tuple(operation.get("key_fields") or ())
        if not isinstance(values, dict) or not values:
            raise ValueError("business operation requires non-empty values")
        columns = list(values.keys())
        for column in columns:
            cls._identifier(column)
        for field in key_fields:
            cls._identifier(field)
            if field not in values:
                raise ValueError("key field %s missing from values" % field)

        update_fields = operation.get("update_fields")
        if update_fields is None:
            update_fields = [column for column in columns if column not in key_fields]
        for field in update_fields:
            cls._identifier(field)
            if field not in values:
                raise ValueError("update field %s missing from values" % field)

        quoted = lambda name: "`%s`" % name
        sql = "INSERT INTO %s (%s) VALUES (%s) AS new" % (
            quoted(table), ",".join(quoted(column) for column in columns),
            ",".join(["%s"] * len(columns)),
        )
        if update_fields:
            sql += " ON DUPLICATE KEY UPDATE " + ",".join(
                "%s=new.%s" % (quoted(field), quoted(field))
                for field in update_fields
            )
        cursor.execute(sql, tuple(values[column] for column in columns))

    @staticmethod
    def _identifier(value):
        if not isinstance(value, str) or not _IDENTIFIER.match(value):
            raise ValueError("unsafe SQL identifier: %r" % (value,))
        return value

    @staticmethod
    def _handle_error(failure, item, spider):
        spider.logger.error(
            "business write failed spider=%s error=%s", spider.name, failure.value
        )
        return failure


MysqlTwistedPipline = MysqlTwistedPipeline
