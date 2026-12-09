import importlib
import json
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from django.core.management import call_command
from django.test import SimpleTestCase


class PlanningCommandTests(SimpleTestCase):
    def test_live_admin_mode_reads_and_closes_client_without_publishing(self):
        publisher = importlib.import_module('apps.robot.management.commands.publicar-prontos').Command
        class Client:
            closed = False
            def close(self): self.closed = True
        client = Client()
        with TemporaryDirectory() as directory:
            root = Path(directory)
            inventory, extraction, output = root/'inventory.json', root/'extraction.json', root/'plan.json'
            inventory.write_text(json.dumps({'sources': []}), encoding='utf-8')
            extraction.write_text(json.dumps({'documents': []}), encoding='utf-8')
            with patch('apps.robot.local_api.RobotApiClient', return_value=client), \
                    patch.object(publisher,'read_admin',return_value=[{'status':'publicado','id':1}]):
                call_command('planejar-publicacoes', inventory=inventory, extraction=extraction,
                             consultar_api=True, output=output, stdout=StringIO())
            plan = json.loads(output.read_text(encoding='utf-8'))
            self.assertTrue(client.closed)
            self.assertFalse(plan['execution_allowed'])
            self.assertEqual(plan['published_admin'], 1)
            self.assertTrue(plan['admin_checked_at'])
