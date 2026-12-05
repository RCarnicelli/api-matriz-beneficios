import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from main import app
from restore_inventory import prepare, restore
from semantic import embed, SemanticError
from swipe_queries import SwipeReadError

INVENTORY = Path(__file__).with_name('restoration_inventory.json')


class RestorationTests(unittest.TestCase):
    def test_offline_plan_never_connects(self):
        with patch('psycopg.connect') as connect:
            plan = restore(INVENTORY)
        connect.assert_not_called()
        self.assertEqual((plan['total_documentado'], plan['consultaveis'], plan['quarentena']), (42, 38, 4))
        self.assertFalse(plan['aplicado'])
        for item, row in prepare(INVENTORY):
            if row is not None:
                self.assertNotIn('embedding', row)
                self.assertNotIn('embedded_at', row)
                if item['nivel_recuperacao'] == 'parcial_com_fonte':
                    self.assertIsNone(row['hook'])

    def test_duplicate_or_missing_evidence_rejected(self):
        original = json.loads(INVENTORY.read_text())
        duplicate = copy.deepcopy(original)
        duplicate['registros'].append(duplicate['registros'][0])
        invalid = copy.deepcopy(original)
        invalid['registros'][0]['registro_preservado']['taxonomy'] = {}
        with tempfile.TemporaryDirectory() as temporary:
            p = Path(temporary)/'inventory.json'
            for data in (duplicate, invalid):
                p.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    prepare(p)

    def test_admin_and_discovery_fail_closed(self):
        client = app.test_client()
        with patch.dict(os.environ, {}, clear=True), patch('main.init_database') as migrate, \
             patch('main.capturar_pagina') as crawl:
            for route in ('/init-db', '/seed-db', '/coletar-swipes'):
                self.assertEqual(client.get(route).status_code, 405)
                self.assertEqual(client.post(route).status_code, 503)
            migrate.assert_not_called()
            crawl.assert_not_called()
        with patch.dict(os.environ, {'SWIPE_ADMIN_ENABLED':'1', 'SWIPE_ADMIN_TOKEN':'x'*32}), \
             patch('main.init_database', side_effect=RuntimeError('secret-dsn')):
            self.assertEqual(client.post('/init-db').status_code, 401)
            response = client.post('/init-db', headers={'Authorization':'Bearer '+'x'*32})
            self.assertEqual(response.status_code, 500)
            self.assertNotIn('secret-dsn', response.text)

    def test_readiness_tracks_database_and_sanitizes_failures(self):
        client = app.test_client()
        with patch('main._query', side_effect=SwipeReadError('secret-dsn')):
            self.assertEqual(client.get('/health/live').status_code, 200)
            for path in ('/health/ready', '/db-status'):
                response = client.get(path)
                self.assertEqual(response.status_code, 503)
                self.assertNotIn('secret-dsn', response.text)
        with patch('main._query', return_value=[]):
            self.assertEqual(client.get('/health/ready').status_code, 200)

    def test_paid_embeddings_disabled_before_any_io(self):
        with patch.dict(os.environ, {}, clear=True), patch('semantic.requests.post') as request, \
             patch('semantic.connection') as database:
            with self.assertRaises(SemanticError):
                embed(['test'], 'query')
            request.assert_not_called()
            database.assert_not_called()

    def test_asgi_startup_has_no_migration(self):
        import asgi
        self.assertNotIn('init_database', vars(asgi))
