import importlib
import json
from pathlib import Path
from django.conf import settings
from django.utils import timezone
from django.core.management.base import BaseCommand, CommandError
from apps.robot.publication_planning import build_plan


class Command(BaseCommand):
    help = 'Identifica próximo passo dos candidatos e rascunhos; não publica nem altera dados remotos.'

    def add_arguments(self, parser):
        for key in ('inventory','extraction','output'):
            parser.add_argument('--'+key, type=Path, required=True)
        group = parser.add_mutually_exclusive_group(required=True)
        group.add_argument('--admin-snapshot', type=Path)
        group.add_argument('--consultar-api', action='store_true')
        parser.add_argument('--api-url', default='https://servenegociosimobiliarios.com.br')
        parser.add_argument('--auth-file', type=Path, default=settings.BASE_DIR/'reports/fontes/api-auth.json')
        parser.add_argument('--media-review', type=Path, action='append', default=[])

    def handle(self, **options):
        inputs = [options[k] for k in ('inventory','extraction','admin_snapshot','auth_file') if options.get(k)]+options['media_review']
        if options['output'].resolve() in {p.resolve() for p in inputs}:
            raise CommandError('A saída deve preservar os arquivos de entrada.')
        def read(path): return json.loads(path.read_text(encoding='utf-8'))
        extraction = read(options['extraction'])
        if options.get('consultar_api'):
            from apps.robot.local_api import RobotApiClient
            client = RobotApiClient(options['api_url'], auth_file=options['auth_file'])
            try:
                rows = importlib.import_module('apps.robot.management.commands.publicar-prontos').Command.read_admin(client, options['api_url'])
                snapshot = {'results': rows, 'checked_at': timezone.now().isoformat()}
            finally:
                client.close()
        else:
            snapshot = read(options['admin_snapshot'])
        review = {}
        for path in options['media_review']:
            for key, proof in read(path).items():
                if key in review and any(review[key].get(k) != proof.get(k) for k in ('url','sha256')):
                    raise CommandError('Vistorias conflitantes para a mesma imagem.')
                review[key] = proof
        resolve = importlib.import_module('apps.robot.management.commands.reprocessar-fontes').evidence_path
        documents = [(doc, read(resolve(doc['evidence_file'], options['extraction'].resolve())))
                     for doc in extraction['documents'] if doc.get('evidence_file') and not doc.get('error')]
        result = build_plan(read(options['inventory']), documents, snapshot['results'], review,
                            admin_checked_at=snapshot.get('checked_at'))
        importlib.import_module('apps.robot.management.commands.extrair-fontes').Command.write_report(options['output'], result)
        self.stdout.write(json.dumps({k: result[k] for k in ('offers_analyzed','published_admin','drafts_admin','states','draft_states')}))
