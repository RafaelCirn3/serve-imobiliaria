from django.core.management.base import BaseCommand
from apps.properties.catalog_queue import process_one


class Command(BaseCommand):
    help = 'Processa uma tarefa autorizada da fila persistente do catálogo.'

    def handle(self, *args, **options):
        self.stdout.write(str(process_one()))
