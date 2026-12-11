"""Requires PostgreSQL: verify actual row locks instead of simulating SQLite locking."""
from concurrent.futures import ThreadPoolExecutor
from unittest import skipUnless
from django.contrib.auth import get_user_model
from django.db import connection,connections
from django.test import TransactionTestCase
from .catalog_queue import claim
from .models import CatalogTask,CatalogQueue,CatalogMutex


@skipUnless(connection.vendor=='postgresql','PostgreSQL is required to verify concurrent SELECT FOR UPDATE claims.')
class CatalogConcurrencyTests(TransactionTestCase):
    def test_only_one_worker_claims_the_single_queue_slot(self):
        user=get_user_model().objects.create_user(username='concurrent',is_staff=True)
        CatalogMutex.objects.create(name='catalog')
        CatalogQueue.objects.create(name='catalog',paused=False)
        for _ in range(2): CatalogTask.objects.create(owner=user,kind='cadastrar',payload={'campos':{}})
        def run():
            try: return claim()
            finally: connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _:run(),range(2)))
        self.assertEqual(sum(r is not None for r in results),1)
        self.assertEqual(CatalogTask.objects.filter(state='cadastrando').count(),1)
