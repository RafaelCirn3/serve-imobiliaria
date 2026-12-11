"""Single-slot persistent catalog queue. Database is authoritative, Redis only wakes workers."""
import hashlib
import json
from datetime import timedelta
from uuid import UUID
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from .models import CatalogTask,CatalogQueue,CatalogMutex,CatalogOperation,Property
from .catalog_domain import require,integer,property_for,task_data,diagnosis,mutate,snapshot
from .serializers import AdminPropertySerializer

TERMINAL={'concluida','parcial','falha','cancelada','aguardando_revisao'}


def queue_snapshot(task_ids=()):
    q=CatalogQueue.objects.filter(name='catalog').first()
    return {'pausada':q.paused if q else True,'ativa':str(q.current_task_id) if q and q.current_task_id else None,
        'tarefas':[task_data(t) for t in CatalogTask.objects.filter(pk__in=task_ids)]}


def mutate_queue(operation,data,user):
    before=queue_snapshot()
    affected=[]
    q,_=CatalogQueue.objects.get_or_create(name='catalog')
    result={}
    if operation in ('adicionar_fila','adicionar_lote'):
        items=data.get('itens') if operation=='adicionar_lote' else [data.get('tarefa')]
        require(isinstance(items,list) and 1<=len(items)<=100,'Informe de 1 a 100 tarefas.')
        tasks=[]
        for item in items:
            require(isinstance(item,dict),'Tarefa deve ser objeto.')
            kind=item.get('tipo','preparar')
            require(kind in ('importar','cadastrar','preparar','publicar','publicar_grupo'),'Tipo de tarefa inválido.')
            payload=item.get('dados',{})
            require(isinstance(payload,dict) and len(json.dumps(payload))<128*1024,'Dados de tarefa inválidos ou maiores que 128 KB; use documentos previamente registrados.')
            p=property_for(item) if item.get('imovel_id') else None
            require(p is not None or kind in ('importar','cadastrar'),'Tarefa exige imóvel.')
            if kind=='importar':
                from apps.robot.models import TableUnit
                get_object_or_404(TableUnit,pk=integer(payload.get('unidade_id'),'unidade_id'))
            if kind=='cadastrar': require(isinstance(payload.get('campos'),dict),'Cadastro exige campos.')
            require(type(item.get('prioridade',0)) is int and -1000<=item.get('prioridade',0)<=1000,'Prioridade inválida.')
            task=CatalogTask.objects.create(owner=user,property=p,group=p.grupo_publicacao if p else '',
                source=str(item.get('origem',''))[:1000],priority=item.get('prioridade',0),kind=kind,payload=payload)
            tasks.append(task_data(task))
            affected.append(task.pk)
        result={'tarefas':tasks}
    elif operation in ('pausar_fila','retomar_fila'):
        q.paused=operation=='pausar_fila';q.save();result={'pausada':q.paused}
    else:
        try: task_id=UUID(str(data.get('tarefa_id')))
        except ValueError: raise ValidationError('ID de tarefa inválido.')
        task=get_object_or_404(CatalogTask,pk=task_id)
        affected=[task.pk]
        before['tarefas']=[task_data(task)]
        require(q.current_task_id!=task.pk,'Tarefa em execução; aguarde a etapa terminar antes de modificar.')
        if operation=='priorizar_tarefa':
            priority=data.get('prioridade');require(type(priority) is int and -1000<=priority<=1000,'Prioridade inválida.')
            task.priority=priority
        elif operation=='cancelar_tarefa':
            require(task.state not in ('concluida','cancelada'),'Tarefa já encerrada.')
            task.state='cancelada';task.completed_at=timezone.now()
        elif operation=='reprocessar_tarefa':
            require(task.state in TERMINAL-{'concluida'},'Reprocessamento exige tarefa encerrada ou aguardando revisão.')
            task.state='aguardando';task.completed_at=None;task.failure='';task.progress=0
            # Same task ID and stable command key prevent duplicate imports after recovery.
        task.logs=[*task.logs,{'data':timezone.now().isoformat(),'operacao':operation,'usuario':user.pk}]
        task.save();result=task_data(task)
    return {'antes':before,'depois':queue_snapshot(affected),'resultado':result,'recurso':'fila:catalog'}


def lock_catalog():
    CatalogMutex.objects.get_or_create(name='catalog')
    CatalogMutex.objects.select_for_update().get(name='catalog')


def audit_task(task,phase,before,after):
    from .catalog_api import plain
    key=f'fila:{task.pk}:{task.attempts}:{phase}'
    CatalogOperation.objects.get_or_create(user=task.owner,key=key,defaults={
        'operation':'fila_'+phase,'fingerprint':hashlib.sha256(key.encode()).hexdigest(),
        'property_id':task.property_id,'resource':f'tarefa:{task.pk}','agent':'catalog-worker',
        'correlation_id':str(task.pk),'before':plain(before),'after':plain(after),'response':plain(after),
        'result':task.state})


def stage(task,state,progress):
    task.state=state
    task.progress=progress
    task.logs=[*task.logs,{'data':timezone.now().isoformat(),'estado':state,'progresso':progress}]


def claim():
    with transaction.atomic():
        lock_catalog()
        q,_=CatalogQueue.objects.get_or_create(name='catalog')
        q=CatalogQueue.objects.select_for_update().get(pk=q.pk)
        if q.paused: return None
        if q.current_task_id:
            if q.lease_until and q.lease_until>timezone.now(): return None
            old=CatalogTask.objects.get(pk=q.current_task_id)
            before=task_data(old);old.state='aguardando';old.failure='Retomada após expiração da concessão anterior.'
            old.logs=[*old.logs,{'data':timezone.now().isoformat(),'estado':'retomada_segura'}];old.save()
            audit_task(old,'recuperada',before,task_data(old))
        task=CatalogTask.objects.filter(state='aguardando').first()
        if not task:
            q.current_task=None;q.lease_until=None;q.save();return None
        before=task_data(task)
        if task.property_id:
            before['cadastro']=snapshot(task.property,{})
            if task.kind=='publicar_grupo':
                from .catalog_domain import group_data
                before['grupo']=group_data(task.property,{})
        task.state='validando_fonte' if task.kind=='importar' else 'validando_publicacao' if task.kind.startswith('publicar') else 'cadastrando' if task.kind=='cadastrar' else 'processando_imagens'
        task.attempts+=1;task.started_at=timezone.now();task.progress=5
        task.logs=[*task.logs,{'data':timezone.now().isoformat(),'estado':task.state}];task.save()
        q.current_task=task;q.lease_until=timezone.now()+timedelta(minutes=5);q.generation+=1;q.save()
        audit_task(task,'inicio',before,task_data(task))
        return str(task.pk),q.generation


def process_one():
    claimed=claim()
    if claimed is None: return {'processada':False}
    task_id,generation=claimed
    with transaction.atomic():
        lock_catalog()
        q=CatalogQueue.objects.select_for_update().get(name='catalog')
        if str(q.current_task_id)!=task_id or q.generation!=generation: return {'processada':False,'concessao_antiga':True}
        task=CatalogTask.objects.select_related('owner','property').get(pk=task_id)
        before=task_data(task)
        try:
            with transaction.atomic():
                require(task.owner.is_active and task.owner.is_staff,'Responsável sem autorização administrativa ativa.')
                if task.kind=='importar':
                    from apps.robot.extraction.service import commit_unit
                    stage(task,'cadastrando',25)
                    p,created=commit_unit(task.payload['unidade_id'],with_images=False)
                    task.property=p;task.group=p.grupo_publicacao
                    task.result={'imovel_id':p.pk,'criado':created,'imagens':'revisão explícita necessária'}
                    task.state='aguardando_revisao'
                elif task.kind=='cadastrar':
                    from .catalog_api import duplicates
                    fields=dict(task.payload['campos']);require('status' not in fields,'Fila cadastra somente rascunhos.')
                    require(set(fields)<={k for k,v in AdminPropertySerializer().fields.items() if not v.read_only},'Campos de cadastro desconhecidos ou somente de leitura.')
                    fields['status']='rascunho'
                    serializer=AdminPropertySerializer(data=fields);serializer.is_valid(raise_exception=True)
                    require(not duplicates(serializer.validated_data).exists(),'Cadastro duplicado; consulte o existente.')
                    p=serializer.save();task.property=p;task.group=p.grupo_publicacao
                    task.result={'imovel_id':p.pk};task.state='aguardando_revisao'
                elif task.kind=='preparar':
                    stage(task,'validando_publicacao',40)
                    task.result=diagnosis(task.property,{})
                    task.state='concluida' if task.result['elegivel'] else 'aguardando_revisao'
                elif task.kind=='publicar_grupo':
                    require(task.payload.get('confirmar') is True,'Publicação de grupo exige confirmação explícita no pedido da tarefa.')
                    stage(task,'publicando',60)
                    outcome=mutate('publicar_grupo',{'imovel_id':task.property_id,'confirmar':True},task.owner,{})
                    task.result=outcome['resultado'];task.state='parcial' if task.result['parcial'] else 'concluida' if all(x['resultado'] not in ('pendente','rejeitado') for x in task.result['unidades']) else 'aguardando_revisao'
                else:
                    from .catalog_api import publication_check
                    require(task.payload.get('confirmar') is True,'Publicação exige confirmação explícita no pedido da tarefa.')
                    check=publication_check(task.property,{})
                    if check['valido']:
                        stage(task,'publicando',60)
                        from .catalog_domain import materialize_gallery
                        materialize_gallery(task.property,{})
                        serializer=AdminPropertySerializer(task.property,data={'status':'publicado'},partial=True);serializer.is_valid(raise_exception=True);serializer.save()
                        task.result={'publicado':True,'imovel_id':task.property_id};task.state='concluida'
                    else: task.result=check;task.state='aguardando_revisao'
        except Exception as error:
            logs=task.logs
            task.refresh_from_db()
            task.logs=logs
            task.state='falha'
            task.failure=str(error.detail if isinstance(error,ValidationError) else type(error).__name__)[:2000]
            task.result={'erro':task.failure}
        task.progress=100 if task.state in ('concluida','parcial') else 50
        task.completed_at=timezone.now();task.logs=[*task.logs,{'data':timezone.now().isoformat(),'estado':task.state}];task.save()
        q.current_task=None;q.lease_until=None;q.save()
        after=task_data(task)
        if task.property_id: after['cadastro']=snapshot(task.property,{})
        if task.kind=='publicar_grupo' and task.property_id:
            from .catalog_domain import group_data
            after['grupo']=group_data(task.property,{})
        audit_task(task,'fim',before,after)
        return {'processada':True,'tarefa':str(task.pk),'estado':task.state}
