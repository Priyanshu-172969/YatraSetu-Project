"""
services/db_proxy.py - Patch-friendly database access facade.
Delegates through module `app` when loaded so unittest patches on
`app.fetch_one`, `app.fetch_all`, `app.execute_query`, `app.get_db_cursor`,
and `app.check_db_connection` continue to work transparently across blueprints.
"""

import sys
import db as _db


def _app_mod():
    return sys.modules.get('app')


def fetch_all(query, params=None):
    mod = _app_mod()
    fn = getattr(mod, 'fetch_all', None) if mod else None
    return (fn or _db.fetch_all)(query, params)


def fetch_one(query, params=None):
    mod = _app_mod()
    fn = getattr(mod, 'fetch_one', None) if mod else None
    return (fn or _db.fetch_one)(query, params)


def execute_query(query, params=None, commit=True):
    mod = _app_mod()
    fn = getattr(mod, 'execute_query', None) if mod else None
    return (fn or _db.execute_query)(query, params, commit=commit)


def get_db_cursor(commit=False, dictionary=True):
    mod = _app_mod()
    fn = getattr(mod, 'get_db_cursor', None) if mod else None
    return (fn or _db.get_db_cursor)(commit=commit, dictionary=dictionary)


def check_db_connection():
    mod = _app_mod()
    fn = getattr(mod, 'check_db_connection', None) if mod else None
    return (fn or _db.check_db_connection)()
