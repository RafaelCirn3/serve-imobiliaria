import importlib
import json
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from apps.robot.classification_workflow import replay_classification, review_queue


class Command(BaseCommand):
    help = 'Reclassifica inventário local e gera filas por causa; não altera arquivos remotos nem publica.'

    def add_arguments(self, parser):
        parser.add_argument('--inventory', type=Path, required=True)
        parser.add_argument('--reviewed-sources', type=Path, action='append', default=[])
        parser.add_argument('--output', type=Path, required=True)
        parser.add_argument('--queue-output', type=Path, required=True)

    def handle(self, **options):
        inputs = [options['inventory'], *options['reviewed_sources']]
        outputs = [options['output'], options['queue_output']]
        if len({p.resolve() for p in outputs}) != 2 or any(p.resolve() in {i.resolve() for i in inputs} for p in outputs):
            raise CommandError('As saídas devem preservar entradas e não podem coincidir.')
        original = json.loads(options['inventory'].read_text(encoding='utf-8'))
        proofs = [p for path in options['reviewed_sources'] for p in json.loads(path.read_text(encoding='utf-8'))]
        result = replay_classification(original, proofs)
        queue = review_queue(result)
        write = importlib.import_module('apps.robot.management.commands.extrair-fontes').Command.write_report
        write(options['output'], result)
        write(options['queue_output'], {'classification': result['classification_replay'], **queue})
        self.stdout.write(json.dumps({'classification': result['classification_replay'],
                                     'stages': queue['files_by_stage'], 'tasks': queue['review_tasks_after_scoped_deduplication'],
                                     'duplicates_saved': queue['duplicate_review_occurrences_saved']}))
