from celery import shared_task

from .sync import sync_sources


@shared_task(name="apps.robot.tasks.consultar_fontes_drive")
def consultar_fontes_drive():
    return sync_sources()


@shared_task(name='apps.robot.tasks.processar_catalogo', ignore_result=True, acks_late=True, reject_on_worker_lost=True)
def processar_catalogo():
    from apps.properties.catalog_queue import process_one
    return process_one()
