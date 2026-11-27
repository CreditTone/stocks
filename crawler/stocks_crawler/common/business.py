# -*- coding: utf-8 -*-
"""Helpers for emitting idempotent direct-to-business-table writes."""
from __future__ import unicode_literals


def business_item(table, key_fields, values, update_fields=None, visible=None):
    spec = {"table": table, "key_fields": list(key_fields), "values": values}
    if update_fields is not None:
        spec["update_fields"] = list(update_fields)
    item = dict(visible or {})
    item["_business"] = spec
    return item


def business_operations(operations, visible=None):
    item = dict(visible or {})
    item["_business"] = {"operations": list(operations)}
    return item


def operation(table, key_fields, values, update_fields=None):
    result = {"table": table, "key_fields": list(key_fields), "values": values}
    if update_fields is not None:
        result["update_fields"] = list(update_fields)
    return result
