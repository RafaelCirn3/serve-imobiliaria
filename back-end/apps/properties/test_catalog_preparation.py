"""Full administrative lifecycle against actual serializers, models and audit."""
import base64
import hashlib
from datetime import timedelta
from io import BytesIO
from unittest.mock import patch
from PIL import Image
from django.utils import timezone
from rest_framework.test import APITestCase
from . import test_catalog as catalog_tests
from .models import (Property,PropertyImage,PublicationContent,PublicationValidationProfile,
    CommercialEvidence,CommercialReview,CatalogOperation,CatalogTask,CatalogQueue)
from .catalog_queue import process_one,claim


class PreparationTests(APITestCase):
    setUp=catalog_tests.CatalogTests.setUp
    operate=catalog_tests.CatalogTests.operate
    create=catalog_tests.CatalogTests.create
    ready=catalog_tests.CatalogTests.ready

    def command(self,op,**data):
        return self.operate(op,key='test-'+str(CatalogOperation.objects.count())+'-'+op,**data)

    def read(self,action,p=None,**extra):
        return self.client.get(self.url+'administracao/',{'acao':action,**({'imovel_id':p.pk} if p else {}),**extra})

    def profile(self,p,code='individual-v1',reference=False):
        policy=PublicationValidationProfile.objects.get(code=code)
        if reference: policy.config={**policy.config,'estoque':'referencia_documentada'}
        policy.approved=True;policy.approved_by=self.admin;policy.approved_at=timezone.now();policy.full_clean();policy.save()
        p.perfil_publicacao=policy;p.agrupar_publicacao=code=='empreendimento-v1';p.save()
        return policy

    def evidence(self,p,confirmed=True,expired=False,**changes):
        data={'origem':'Fonte oficial','arquivo_ref':'book.pdf','sha256':'a'*64,
            'data_referencia':str(timezone.localdate()-timedelta(days=1)),
            'valido_ate':(timezone.now()+timedelta(days=-1 if expired else 1)).isoformat(),
            'localizador':{'pagina':1},'informacoes':{'valor':'500000','area_privativa':'60','disponibilidade_confirmada':confirmed}}
        response=self.command('registrar_evidencia',imovel_id=p.pk,**{**data,**changes})
        self.assertEqual(response.status_code,200,response.data)
        return response.data['resultado']['id']

    def stock(self,p,e,availability='confirmada',situation='disponivel'):
        return self.command('revisar_estoque',imovel_id=p.pk,evidencia_id=e,disponibilidade=availability,
            situacao=situation,correspondencia_unidade=True)

    def photos(self,p,land=False):
        for n in range(3 if land else 6):
            stream=BytesIO();Image.new('RGB',(40,30),(n*30,20,40)).save(stream,'PNG')
            response=self.command('imagem',imovel_id=p.pk,arquivo_base64=base64.b64encode(stream.getvalue()).decode())
            self.assertEqual(response.status_code,200,response.data)
            image=p.imagens.order_by('-pk').first()
            category=('lote' if n==0 else 'acesso' if n==1 else 'infraestrutura') if land else ('fachada' if n==0 else 'lazer')
            response=self.command('revisar_imagem',imovel_id=p.pk,imagem_id=image.pk,resultado='aprovada',
                categoria=category,sha256=image.conteudo_sha256,correspondencia=True,evidencias=[{'referencia':'book.pdf p1'}])
            self.assertEqual(response.status_code,200,response.data)
        ids=list(p.imagens.values_list('pk',flat=True))
        self.assertEqual(self.command('reordenar_imagens',imovel_id=p.pk,imagem_ids=ids).status_code,200)
        self.assertEqual(self.command('definir_capa',imovel_id=p.pk,imagem_id=ids[0]).status_code,200)

    def test_individual_lifecycle_and_current_availability(self):
        p=self.create();self.profile(p);self.photos(p)
        e=self.evidence(p);self.assertEqual(self.stock(p,e).status_code,200)
        self.assertTrue(self.read('diagnostico',p).data['elegivel'])
        response=self.command('publicar',imovel_id=p.pk);self.assertEqual(response.status_code,200,response.data)
        public=self.client.get('/api/imoveis/').data['results'][0]
        self.assertEqual(public['disponibilidade'],'confirmada')
        self.assertNotIn('arquivo_ref',str(public));self.assertNotIn('Fornecedor',str(public))
        review=CommercialReview.objects.get(property=p);review.evidence.valid_until=timezone.now()-timedelta(seconds=1);review.evidence.save()
        p.refresh_from_db()
        self.assertFalse(self.read('diagnostico',p).data['elegivel'])
        self.assertEqual(self.client.get('/api/imoveis/').data['results'][0]['disponibilidade'],'sujeita_confirmacao')

    def test_terrain_policy_requires_approval_and_no_interiors(self):
        p=self.create();p.tipo='terreno';p.agrupar_publicacao=False;p.perfil_publicacao=PublicationValidationProfile.objects.get(code='terreno-v1');p.save()
        check=self.read('diagnostico',p)
        self.assertIn('POLITICA_AGUARDA_APROVACAO_ADMINISTRATIVA',str(check.data))
        self.profile(p,'terreno-v1');self.photos(p,land=True)
        e=self.evidence(p);self.assertEqual(self.stock(p,e).status_code,200)
        response=self.command('publicar',imovel_id=p.pk);self.assertEqual(response.status_code,200,response.data)

    def test_old_table_never_confirms_stock(self):
        p=self.create();self.profile(p)
        e=self.evidence(p,expired=True)
        self.assertEqual(self.stock(p,e).status_code,400)
        e=self.evidence(p,confirmed=False)
        self.assertEqual(self.stock(p,e).status_code,400)
        self.assertEqual(self.stock(p,e,'tabela').status_code,200)
        self.assertEqual(self.read('estoque',p).data['confirmadas'],0)

    def test_reference_policy_has_explicit_public_notice_and_blocks_sold(self):
        p=self.create();self.profile(p,reference=True);self.photos(p)
        e=self.evidence(p,confirmed=False,expired=True)
        self.assertEqual(self.stock(p,e,'tabela').status_code,200)
        self.assertEqual(self.command('publicar',imovel_id=p.pk).status_code,200)
        public=self.client.get('/api/imoveis/').data['results'][0]
        self.assertEqual(public['disponibilidade'],'sujeita_confirmacao');self.assertIn('confirmação',public['aviso_comercial'])
        self.command('despublicar',imovel_id=p.pk)
        self.assertEqual(self.stock(p,e,'indisponivel','vendida').status_code,200)
        self.assertEqual(self.command('publicar',imovel_id=p.pk).status_code,400)

    def test_media_review_edit_cover_order_delete_and_audit(self):
        p=self.create();self.profile(p);self.photos(p)
        images=self.read('imagens',p).data['imagens'];first=images[0];second=images[1]
        self.assertEqual(first['largura'],40);self.assertTrue(first['integridade'])
        visual=self.read('visualizar_imagem',p,imagem_id=first['id'])
        self.assertEqual(hashlib.sha256(base64.b64decode(visual.data['arquivo_base64'])).hexdigest(),first['sha256'])
        self.assertEqual(self.command('revisar_imagem',imovel_id=p.pk,imagem_id=first['id'],resultado='aprovada',categoria='fachada',sha256='f'*64,correspondencia=True,evidencias=[{'referencia':'x'}]).status_code,400)
        self.assertEqual(self.command('editar_imagem',imovel_id=p.pk,imagem_id=second['id'],campos={'categoria':'planta'}).status_code,200)
        self.assertFalse(self.read('galeria',p).data['valido'])
        self.assertEqual(self.command('revisar_imagem',imovel_id=p.pk,imagem_id=second['id'],resultado='aprovada',categoria='planta',sha256=second['sha256'],correspondencia=True,evidencias=[{'referencia':'x'}]).status_code,400)
        self.assertEqual(self.command('reordenar_imagens',imovel_id=p.pk,imagem_ids=[first['id']]).status_code,400)
        self.assertEqual(self.command('remover_imagem',imovel_id=p.pk,imagem_id=second['id'],motivo='Planta inadequada').status_code,200)
        audit=CatalogOperation.objects.filter(operation='remover_imagem').get()
        self.assertEqual(len(audit.before['imagens']),6);self.assertEqual(len(audit.after['imagens']),5)
        self.assertEqual(p.imagens.filter(imagem_capa=True).count(),1)

    def content(self,p,e):
        fields={'titulo':'Projeto','descricao':'Edifício com lazer','caracteristicas':['Piscina'],
            'descricao_fonte':{'arquivo_id':'book.pdf','sha256':'a'*64,'paginas':[1]},'fontes':[e]}
        response=self.command('editar_conteudo',imovel_id=p.pk,campos=fields)
        self.assertEqual(response.status_code,200,response.data)
        content=PublicationContent.objects.get(grupo_publicacao=p.grupo_publicacao)
        response=self.command('revisar_conteudo',imovel_id=p.pk,versao=content.versao,evidencia_ids=[e],
            correspondencia_fontes=True,sem_contradicoes=True,sem_afirmacoes_sem_fonte=True)
        self.assertEqual(response.status_code,200,response.data)
        return content

    def test_content_version_review_invalidation_and_public_privacy(self):
        p=self.create();e=self.evidence(p);content=self.content(p,e)
        self.assertTrue(self.read('validar_conteudo',p).data['valido'])
        response=self.command('editar_conteudo',imovel_id=p.pk,campos={'descricao':'Descrição nova'})
        self.assertEqual(response.status_code,200)
        self.assertFalse(self.read('validar_conteudo',p).data['valido'])
        self.assertEqual(self.command('revisar_conteudo',imovel_id=p.pk,versao=content.versao,evidencia_ids=[e],correspondencia_fontes=True,sem_contradicoes=True,sem_afirmacoes_sem_fonte=True).status_code,400)
        self.command('editar_conteudo',imovel_id=p.pk,campos={'descricao':'Fornecedor apresenta o prédio'})
        self.assertIn('INFORMACAO_ADMINISTRATIVA',str(self.read('validar_conteudo',p).data))

    def test_group_publication_partial_and_shared_gallery(self):
        p=self.create();self.profile(p,'empreendimento-v1');e=self.evidence(p);self.content(p,e);self.photos(p)
        other=Property.objects.create(**{**self.fields,'unidade':'102','valor':'500000','area_privativa':'60'})
        other.perfil_publicacao=p.perfil_publicacao;other.save()
        self.assertEqual(self.stock(p,e).status_code,200)
        simulated=self.read('simular_grupo',p).data
        self.assertEqual(simulated['depois']['anuncios'],1)
        result=self.command('publicar_grupo',imovel_id=p.pk,confirmar=True)
        self.assertEqual(result.status_code,200,result.data);self.assertTrue(result.data['resultado']['parcial'])
        self.assertEqual(Property.objects.filter(status='publicado').count(),1)
        self.assertTrue(self.read('galeria',other).data['valido'])

    def test_commercial_update_matches_evidence_preserves_history(self):
        p=self.create();e=self.evidence(p,informacoes={'valor':'600000','area_privativa':'62'})
        self.assertEqual(self.command('atualizar_comercial',imovel_id=p.pk,evidencia_id=e,campos={'valor':'700000'}).status_code,400)
        result=self.command('atualizar_comercial',imovel_id=p.pk,evidencia_id=e,campos={'valor':'600000','area_privativa':'62'})
        self.assertEqual(result.status_code,200,result.data)
        audit=CatalogOperation.objects.get(operation='atualizar_comercial')
        self.assertEqual(audit.before['imovel']['valor'],'500000.00');self.assertEqual(audit.after['imovel']['valor'],'600000.00')
        self.assertEqual(audit.resource,f'imovel:{p.pk}');self.assertTrue(audit.correlation_id)

    def test_grouping_requires_identity_confirmation_and_preserves_images(self):
        p=self.create();e=self.evidence(p)
        other=Property.objects.create(**{**self.fields,'empreendimento':'Projeto destino','unidade':'102'})
        self.assertEqual(self.command('revisar_agrupamento',imovel_id=p.pk,imovel_destino_id=other.pk,evidencia_ids=[e]).status_code,400)
        self.assertEqual(self.command('revisar_agrupamento',imovel_id=p.pk,imovel_destino_id=other.pk,evidencia_ids=[e],confirmar_identidade=True).status_code,200)
        p.refresh_from_db();self.assertEqual(p.grupo_publicacao,other.grupo_publicacao)
        self.assertEqual(p.commercial_evidence.count(),1)

    def test_new_writes_reject_non_admin_and_read_does_not_mutate(self):
        p=self.create();count=CatalogOperation.objects.count()
        for action in ('politicas','imagens','galeria','estoque','grupo','validar_agrupamento','preparar','pendencias','elegiveis','fila'):
            self.assertEqual(self.read(action,p).status_code,200,action)
        self.assertEqual(CatalogOperation.objects.count(),count);self.assertEqual(CatalogQueue.objects.count(),0)
        self.admin.is_staff=False;self.admin.save()
        self.assertEqual(self.command('pausar_fila').status_code,403)

    def add_task(self,p=None,kind='preparar',**payload):
        item={'tipo':kind,'dados':payload}
        if p: item['imovel_id']=p.pk
        response=self.command('adicionar_fila',tarefa=item)
        self.assertEqual(response.status_code,200,response.data)
        return CatalogTask.objects.get(pk=response.data['resultado']['tarefas'][0]['id'])

    def test_queue_persistence_pause_permission_review_and_retry(self):
        p=self.create();task=self.add_task(p)
        self.assertFalse(process_one()['processada'])
        self.assertEqual(self.command('retomar_fila').status_code,200)
        self.assertEqual(process_one()['estado'],'aguardando_revisao')
        task.refresh_from_db();self.assertEqual(task.attempts,1)
        self.assertEqual(self.read('tarefa',tarefa_id=str(task.pk)).data['estado'],'aguardando_revisao')
        self.assertEqual(self.command('reprocessar_tarefa',tarefa_id=str(task.pk)).status_code,200)
        self.admin.is_staff=False;self.admin.save()
        self.assertEqual(process_one()['estado'],'falha')
        self.assertEqual(Property.objects.filter(status='publicado').count(),0)

    def test_queue_lease_prevents_two_claims_and_recovers_restart(self):
        p=self.create();task=self.add_task(p);self.command('retomar_fila')
        first=claim();self.assertIsNotNone(first);self.assertIsNone(claim())
        q=CatalogQueue.objects.get();q.lease_until=timezone.now()-timedelta(seconds=1);q.save()
        result=process_one();self.assertEqual(result['estado'],'aguardando_revisao')
        task.refresh_from_db();self.assertEqual(task.attempts,2)
        self.assertTrue(CatalogOperation.objects.filter(operation='fila_recuperada').exists())

    def test_queue_batch_atomic_priority_cancel_and_failure(self):
        p=self.create()
        bad=self.command('adicionar_lote',itens=[{'imovel_id':p.pk},{'tipo':'unknown'}])
        self.assertEqual(bad.status_code,400);self.assertEqual(CatalogTask.objects.count(),0)
        first=self.add_task(p);second=self.add_task(p)
        self.assertEqual(self.command('priorizar_tarefa',tarefa_id=str(second.pk),prioridade=10).status_code,200)
        self.assertEqual(self.command('cancelar_tarefa',tarefa_id=str(first.pk)).status_code,200)
        self.command('retomar_fila');self.assertEqual(claim()[0],str(second.pk))
        self.assertEqual(self.command('cancelar_tarefa',tarefa_id=str(second.pk)).status_code,400)

    def test_queue_registration_failure_rolls_back_property_and_retry(self):
        task=self.add_task(kind='cadastrar',campos={**self.fields,'agrupar_publicacao':False})
        self.command('retomar_fila')
        with patch('apps.properties.catalog_queue.AdminPropertySerializer.save',side_effect=RuntimeError('test')):
            self.assertEqual(process_one()['estado'],'falha')
        self.assertEqual(Property.objects.count(),0)
        self.command('reprocessar_tarefa',tarefa_id=str(task.pk))
        self.assertEqual(process_one()['estado'],'aguardando_revisao')
        self.assertEqual(Property.objects.count(),1)
        self.assertFalse(process_one()['processada'])

    def test_policy_is_immutable_after_approval(self):
        p=self.create();profile=self.profile(p)
        profile.config={**profile.config,'min_fotos':1}
        from django.core.exceptions import ValidationError
        with self.assertRaises(ValidationError): profile.full_clean()

    def test_source_warning_resolution_is_explicit_and_invalidated_by_changes(self):
        from apps.robot.models import TableImport,TableUnit
        p=self.create();self.profile(p)
        doc=TableImport.objects.create(identity='source-1',content_sha256='a'*64,filename='table.csv',parser_version='test')
        origin=TableUnit.objects.create(document=doc,index=1,fields=self.fields,reviewed=True,imported_property=p,warnings=['CAMPO_PENDENTE:valor'])
        e=self.evidence(p)
        self.assertIn('REVISAO_DA_FONTE_PENDENTE',str(self.read('diagnostico',p).data))
        result=self.command('revisar_estoque',imovel_id=p.pk,evidencia_id=e,disponibilidade='confirmada',situacao='disponivel',
            correspondencia_unidade=True,pendencias_resolvidas=[{'codigo':'CAMPO_PENDENTE:valor','motivo':'Preço conferido na fonte atual','campos':['valor']}])
        self.assertEqual(result.status_code,200,result.data)
        from .catalog_domain import source_issues
        self.assertEqual(source_issues(p,origin),[])
        p.valor='600000';p.save()
        self.assertEqual(source_issues(p,origin),['REVISAO_DA_FONTE_PENDENTE'])
        origin.refresh_from_db();self.assertEqual(origin.warnings,['CAMPO_PENDENTE:valor'])

    def test_queue_import_multiple_units_reuses_existing_import_service(self):
        from apps.robot.models import TableImport,TableUnit
        doc=TableImport.objects.create(identity='batch-1',content_sha256='a'*64,filename='table.csv',parser_version='test',developer_profile='generico')
        units=[TableUnit.objects.create(document=doc,index=n,fields={**self.fields,'unidade':str(n)}) for n in (101,102)]
        items=[{'tipo':'importar','dados':{'unidade_id':u.pk}} for u in units]
        added=self.command('adicionar_lote',itens=items)
        self.assertEqual(added.status_code,200,added.data)
        self.command('retomar_fila')
        for u in units: self.assertEqual(process_one()['estado'],'aguardando_revisao')
        self.assertEqual(Property.objects.count(),2)
        repeated=self.command('adicionar_lote',itens=items)
        self.assertEqual(repeated.status_code,200)
        for u in units: self.assertEqual(process_one()['estado'],'aguardando_revisao')
        self.assertEqual(Property.objects.count(),2)
        self.assertEqual(Property.objects.filter(status='publicado').count(),0)

    def test_existing_publications_remain_unchanged_by_preparation(self):
        p=self.create();p.status='publicado';p.save()
        before=self.client.get('/api/imoveis/').data
        for action in ('diagnostico','grupo','simular_grupo','preparar','galeria'):
            self.assertEqual(self.read(action,p).status_code,200)
        self.assertEqual(self.client.get('/api/imoveis/').data,before)
        self.assertEqual(self.command('editar_imagem',imovel_id=p.pk,imagem_id=1,campos={'legenda':'x'}).status_code,400)

    def test_every_new_write_requires_staff(self):
        from .catalog_domain import WRITE_OPERATIONS
        self.client.force_authenticate(None)
        for operation in WRITE_OPERATIONS:
            self.assertEqual(self.command(operation).status_code,401,operation)

    def test_policy_approval_requires_human_superuser_and_is_audited(self):
        from django.contrib.admin.sites import AdminSite
        from django.test import RequestFactory
        from .admin import PublicationValidationProfileAdmin
        policy=PublicationValidationProfile.objects.get(code='terreno-v1')
        view=PublicationValidationProfileAdmin(PublicationValidationProfile,AdminSite())
        request=RequestFactory().post('/admin/');request.user=self.admin
        view.approve_policy(request,PublicationValidationProfile.objects.filter(pk=policy.pk))
        policy.refresh_from_db();self.assertFalse(policy.approved)
        self.admin.is_superuser=True;self.admin.save()
        view.approve_policy(request,PublicationValidationProfile.objects.filter(pk=policy.pk))
        policy.refresh_from_db();self.assertTrue(policy.approved)
        self.assertEqual(CatalogOperation.objects.get(operation='aprovar_politica').user,self.admin)

    def test_duplicate_identity_normalizes_names_but_preserves_unit_numbers(self):
        p=self.create();p.empreendimento='Edifício Teste';p.unidade='001';p.save()
        fields={**self.fields,'empreendimento':'Edificio Teste','unidade':'001'}
        self.assertEqual(self.client.get(self.url+'duplicidades/',{'empreendimento':'Edificio Teste'}).data['count'],1)
        self.assertEqual(self.command('criar',campos=fields).status_code,409)
        self.assertEqual(self.command('criar',campos={**fields,'unidade':'1'}).status_code,200)

    def test_publishing_shared_gallery_freezes_links_without_publishing_source(self):
        source=self.create();self.profile(source,'empreendimento-v1')
        evidence=self.evidence(source);self.content(source,evidence);self.photos(source)
        target=Property.objects.create(**{**self.fields,'unidade':'102','valor':'500000','area_privativa':'60'})
        target.perfil_publicacao=source.perfil_publicacao;target.save()
        self.assertEqual(self.stock(target,evidence).status_code,200)
        self.assertEqual(target.imagens.count(),0)
        response=self.command('publicar',imovel_id=target.pk)
        self.assertEqual(response.status_code,200,response.data)
        source.refresh_from_db();self.assertEqual(source.status,'rascunho')
        self.assertEqual(target.imagens.count(),6)
        first=target.imagens.first();self.assertEqual(first.imagem.name,source.imagens.first().imagem.name)
        self.assertEqual(first.vistoria['vinculo_compartilhado']['imovel_origem_id'],source.pk)
        public=self.client.get('/api/imoveis/').data['results'][0]
        self.assertEqual(len(public['imagens']),6)
        source.imagens.update(legenda='draft changed',vistoria_pendente=True)
        self.assertEqual(self.client.get('/api/imoveis/').data['results'][0],public)
