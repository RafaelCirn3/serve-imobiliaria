"""Reusable administrative preparation services. No implicit approvals."""
import base64
import hashlib
import re
from collections import Counter
from io import BytesIO
from django.shortcuts import get_object_or_404
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from PIL import Image
from rest_framework.exceptions import ValidationError
from apps.locations.normalization import normalized
from .models import (Property, PropertyImage, PublicationContent, CommercialEvidence, CommercialReview,
                     PublicationValidationProfile, CatalogTask, CatalogQueue)
from .privacy import commercial_aliases, public_text
from .publications import PublicationGroups
from .serializers import AdminPropertySerializer, PropertyImageSerializer, PublicationContentSerializer

CATEGORIES = ('fachada','lazer','internos','lote','acesso','infraestrutura','planta','documento','inadequada')
ORDER = {'fachada':0,'lote':0,'acesso':1,'lazer':1,'infraestrutura':1,'internos':2}
WRITE_OPERATIONS = {'editar_imagem','reordenar_imagens','definir_capa','revisar_imagem','remover_imagem',
    'editar_conteudo','revisar_conteudo','registrar_evidencia','revisar_estoque','atualizar_comercial',
    'revisar_agrupamento','publicar_grupo','adicionar_fila','adicionar_lote','priorizar_tarefa',
    'pausar_fila','retomar_fila','cancelar_tarefa','reprocessar_tarefa'}
READ_OPERATIONS = {'imagens','visualizar_imagem','galeria','conteudo','validar_conteudo','estoque','grupo',
    'validar_agrupamento','simular_grupo','pendencias','diagnostico','elegiveis','preparar','fila','tarefa','politicas'}


def require(condition, message):
    if not condition: raise ValidationError(message)


def integer(value, label='id'):
    require(type(value) is int and value>0, f'{label} deve ser inteiro positivo.')
    return value


def property_for(data):
    return get_object_or_404(Property, pk=integer(data.get('imovel_id'),'imovel_id'))


def group_members(p):
    return Property.objects.filter(grupo_publicacao=p.grupo_publicacao).order_by('id') if p.grupo_publicacao else Property.objects.filter(pk=p.pk)


def policy_for(p):
    profile=p.perfil_publicacao
    if profile is None: return None, []
    if not profile.approved or not profile.approved_by_id or not profile.approved_at:
        return None,['POLITICA_AGUARDA_APROVACAO_ADMINISTRATIVA']
    try: profile.clean()
    except (DjangoValidationError,TypeError,KeyError): return None,['POLITICA_INVALIDA']
    c=profile.config
    issues=[]
    if p.tipo not in c['tipos'] or (c['agrupamento']=='grupo' and not p.grupo_publicacao) or (c['agrupamento']=='individual' and p.grupo_publicacao):
        issues.append('POLITICA_INCOMPATIVEL_COM_IMOVEL')
    return c,issues


def image_bytes(image):
    try:
        with image.imagem.open('rb') as stream: raw=stream.read(10*1024*1024+1)
        require(len(raw)<=10*1024*1024,'Arquivo excede 10 MB.')
        with Image.open(BytesIO(raw)) as decoded:
            decoded.load();dimensions={'largura':decoded.width,'altura':decoded.height}
        return raw,dimensions
    except (OSError,ValueError,Image.DecompressionBombError):
        raise ValidationError('Arquivo de imagem ausente ou inválido.')


def image_data(image,context):
    data=dict(PropertyImageSerializer(image,context=context).data)
    data.update(sha256=image.conteudo_sha256,origem={'drive_id':image.origem_drive_id,
        'drive_url':image.origem_drive_url,'pasta_id':image.origem_pasta_id},vistoria=image.vistoria)
    try:
        raw,dimensions=image_bytes(image)
        data.update(**dimensions,tamanho_bytes=len(raw),integridade=bool(image.conteudo_sha256 and hashlib.sha256(raw).hexdigest()==image.conteudo_sha256))
    except ValidationError as error: data.update(integridade=False,erro=str(error.detail))
    return data


def gallery_check(p,context):
    config,issues=policy_for(p)
    source=p
    if config and not p.imagens.exists() and p.grupo_publicacao:
        candidates=[x for x in group_members(p).prefetch_related('imagens')
            if x.imagens.exists() and all(i.categoria in ('fachada','lazer','lote','acesso','infraestrutura') for i in x.imagens.all())]
        if candidates: source=max(candidates,key=lambda x:len(x.imagens.all()))
    photos=[image_data(i,context) for i in source.imagens.all()]
    low,high=(config['min_fotos'],config['max_fotos']) if config else (6,10)
    if not low<=len(photos)<=high: issues.append('QUANTIDADE_DE_FOTOS')
    allowed=config['categorias'] if config else ['fachada','lazer','internos']
    covers=config['capa'] if config else ['fachada']
    if sum(i['imagem_capa'] for i in photos)!=1 or not photos or not photos[0]['imagem_capa'] or photos[0]['categoria'] not in covers:
        issues.append('CAPA_INVALIDA')
    ranks=[ORDER.get(i['categoria'],9) for i in photos]
    if ranks!=sorted(ranks) or any(i['categoria'] not in allowed for i in photos): issues.append('CATEGORIAS_OU_ORDEM_INVALIDAS')
    if config and len({i['ordem'] for i in photos})!=len(photos): issues.append('ORDENS_DE_IMAGEM_REPETIDAS')
    if not config:
        from apps.robot.publication_readiness import CAPS
        counts=Counter(i['categoria'] for i in photos)
        if any(counts[k]>v for k,v in CAPS.items()): issues.append('LIMITES_DA_GALERIA')
    if len({i['sha256'] for i in photos})!=len(photos): issues.append('IMAGENS_DUPLICADAS')
    for photo in photos:
        if not photo['integridade']: issues.append('CONTEUDO_DE_IMAGEM_DIVERGENTE')
        if photo['vistoria_pendente'] or not photo['sha256'] or not photo['categoria']: issues.append('VISTORIA_DE_IMAGEM_PENDENTE')
    return {'valido':not issues,'pendencias':sorted(set(issues)),'quantidade':len(photos),'imagens':photos,'fonte_imovel_id':source.pk}


def content_for(p):
    require(bool(p.grupo_publicacao),'Conteúdo compartilhado exige grupo de publicação.')
    return PublicationContent.objects.filter(grupo_publicacao=p.grupo_publicacao).first()


def materialize_gallery(p,context):
    """Freeze reviewed common-gallery links on publication; draft edits cannot change them."""
    check=gallery_check(p,context)
    require(check['valido'],check)
    if check['fonte_imovel_id']==p.pk: return
    source=get_object_or_404(Property,pk=check['fonte_imovel_id'],grupo_publicacao=p.grupo_publicacao)
    for image in source.imagens.all():
        require(image.categoria in ('fachada','lazer','lote','acesso','infraestrutura'),'Interiores não podem ser compartilhados.')
        PropertyImage.objects.create(imovel=p,imagem=image.imagem.name,categoria=image.categoria,
            legenda=image.legenda,ordem=image.ordem,imagem_capa=image.imagem_capa,
            conteudo_sha256=image.conteudo_sha256,vistoria_pendente=False,
            origem_drive_id=image.origem_drive_id,origem_drive_url=image.origem_drive_url,origem_pasta_id=image.origem_pasta_id,
            vistoria={**image.vistoria,'vinculo_compartilhado':{'imagem_origem_id':image.pk,'imovel_origem_id':source.pk,
                'grupo':p.grupo_publicacao,'vinculado_em':timezone.now().isoformat()}})


def content_check(p):
    content=content_for(p)
    if not content: return {'valido':False,'pendencias':['CONTEUDO_AUSENTE']}
    issues=[]
    if not content.descricao.strip(): issues.append('DESCRICAO_AUSENTE')
    if not content.descricao_fonte or not content.fontes: issues.append('FONTES_INCOMPLETAS')
    text=' '.join(str(getattr(content,f)) for f in ('titulo','descricao','localizacao','caracteristicas','diferenciais','infraestrutura'))
    if any(re.search(r'(?<!\w)'+re.escape(alias)+r'(?!\w)',text,re.IGNORECASE)
            for alias in commercial_aliases(group_members(p))): issues.append('INFORMACAO_ADMINISTRATIVA_NO_TEXTO')
    if not content.descricao_aprovada or not content.revisado_por_id or not content.revisao.get('correspondencia_fontes'): issues.append('REVISAO_DOCUMENTAL_PENDENTE')
    if content.revisao.get('versao')!=content.versao: issues.append('REVISAO_DE_VERSAO_ANTIGA')
    return {'valido':not issues,'pendencias':issues,'versao':content.versao,
            'verificacao_semantica':'revisao explicita documentada; nao inferida automaticamente'}


def evidence_data(e):
    return {'id':e.pk,'origem':e.source,'arquivo_ref':e.reference,'sha256':e.sha256,
        'documento_id':str(e.document_id) if e.document_id else None,'data_referencia':e.reference_date.isoformat(),
        'valido_ate':e.valid_until.isoformat() if e.valid_until else None,'localizador':e.locator,
        'informacoes':e.extracted,'responsavel':e.created_by_id,'registrado_em':e.created_at.isoformat()}


def stock_row(p):
    review=CommercialReview.objects.filter(property=p).select_related('evidence').first()
    if not review: return {'imovel_id':p.pk,'unidade':p.unidade,'disponibilidade':'desconhecida',
        'situacao':p.status if p.status in ('vendido','alugado') else 'desconhecida','confirmada_atual':False,'evidencia':None}
    e=review.evidence
    current=review.availability=='confirmada' and review.situation=='disponivel' and e.valid_until and timezone.now()<e.valid_until and e.reference_date<=timezone.localdate()
    return {'imovel_id':p.pk,'unidade':p.unidade,'disponibilidade':review.availability,'situacao':review.situation,
        'confirmada_atual':bool(current),'evidencia':evidence_data(e),'responsavel':review.reviewed_by_id,
        'revisado_em':review.reviewed_at.isoformat(),'observacoes':review.notes,'resolucoes_fonte':review.source_resolution}


def stock_check(p,config):
    row=stock_row(p)
    if row['situacao'] in ('vendida','alugada','reservada','vendido','alugado') or row['disponibilidade']=='indisponivel': return ['UNIDADE_NAO_DISPONIVEL']
    if row['confirmada_atual']: return []
    if config and config['estoque']=='referencia_documentada' and row['evidencia'] and row['disponibilidade'] in ('tabela','sujeita_confirmacao'): return []
    return ['ESTOQUE_SEM_COMPROVACAO_VIGENTE']


def source_issues(p,origin):
    if not origin: return []
    review=CommercialReview.objects.filter(property=p).first()
    resolution=review.source_resolution if review else {}
    resolved=resolution.get('pendencias',{}) if resolution.get('unidade_fonte_id')==origin.pk else {}
    def current(item):
        return item and all(str(getattr(p,k,None))==str(v) for k,v in item.get('valores',{}).items())
    if not origin.reviewed or any(not current(resolved.get(code)) for code in origin.warnings):
        return ['REVISAO_DA_FONTE_PENDENTE']
    return []


def snapshot(p,context):
    content=PublicationContent.objects.filter(grupo_publicacao=p.grupo_publicacao).first() if p.grupo_publicacao else None
    return {'imovel':AdminPropertySerializer(p,context=context).data,
        'imagens':[image_data(i,context) for i in p.imagens.all()],
        'conteudo':PublicationContentSerializer(content).data if content else None,'estoque':stock_row(p),
        'evidencias':[evidence_data(e) for e in p.commercial_evidence.all()]}


def group_data(p,context):
    members=list(group_members(p).prefetch_related('imagens'))
    prices=[x.valor for x in members if x.valor and not PublicationGroups.explicitly_unavailable(x)]
    areas={f:{'min':str(min(v)),'max':str(max(v))} for f in ('area_total','area_privativa','area_informada') if (v:=[getattr(x,f) for x in members if getattr(x,f)])}
    content=PublicationContent.objects.filter(grupo_publicacao=p.grupo_publicacao).first() if p.grupo_publicacao else None
    gallery=max(members,key=lambda x:x.imagens.count())
    return {'chave':p.grupo_publicacao,'empreendimento':p.empreendimento,
        'unidades':[{'id':x.pk,'unidade':x.unidade,'status':x.status} for x in members],
        'publicadas':[x.pk for x in members if x.status=='publicado'],'rascunhos':[x.pk for x in members if x.status=='rascunho'],
        'galeria_compartilhada':{'imovel_id':gallery.pk,'imagens':[image_data(i,context) for i in gallery.imagens.all()],
            'regra':'uma galeria coerente; interiores de unidades distintas nao sao combinados'},
        'conteudo':PublicationContentSerializer(content).data if content else None,
        'precos':{'min':str(min(prices)),'max':str(max(prices))} if prices else None,'areas':areas}


def grouping_check(p):
    from .catalog_api import duplicates
    matches=list(duplicates(vars(p),p.pk).values_list('pk',flat=True))
    related=Property.objects.exclude(pk=p.pk).filter(cidade_busca=p.cidade_busca)
    from difflib import SequenceMatcher
    suggestions=[]
    for x in related:
        exact=bool(p.empreendimento and normalized(x.empreendimento)==normalized(p.empreendimento))
        same_source=bool(p.origem_comercial or p.construtora) and normalized(x.origem_comercial or x.construtora)==normalized(p.origem_comercial or p.construtora)
        same_address=bool(p.logradouro_busca) and p.logradouro_busca==x.logradouro_busca
        similar=bool(p.empreendimento and x.empreendimento) and SequenceMatcher(None,normalized(x.empreendimento),normalized(p.empreendimento)).ratio()>=.82
        if exact or (similar and (same_source or same_address)):
            suggestions.append({'imovel_id':x.pk,'empreendimento':x.empreendimento,'grupo':x.grupo_publicacao,
                'origem':x.origem_comercial or x.construtora,'somente_sugestao':True,
                'evidencias_estruturais':{'nome_exato':exact,'nome_semelhante':similar,'mesma_origem':same_source,'mesmo_logradouro':same_address}})
    issues=['UNIDADE_DUPLICADA'] if matches else []
    if any(x['grupo']!=p.grupo_publicacao for x in suggestions): issues.append('GRUPOS_FRAGMENTADOS_OU_ORIGENS_DISTINTAS')
    if any(not x['evidencias_estruturais']['nome_exato'] for x in suggestions): issues.append('DIVERGENCIA_DE_NOMENCLATURA')
    if p.agrupar_publicacao and not p.grupo_publicacao: issues.append('IDENTIDADE_DE_GRUPO_INCOMPLETA')
    return {'pendencias':issues,'duplicidades':matches,'relacionados':suggestions,'agrupamento_automatico':False}


def diagnosis(p,context):
    from .catalog_api import publication_check
    validation=publication_check(p,context)
    tools={'FOTO':'robot_editar_imagem_imovel','IMAGEM':'robot_revisar_imagem_imovel','CAPA':'robot_definir_capa_imovel',
        'GALERIA':'robot_validar_galeria_imovel','ESTOQUE':'robot_revisar_estoque_empreendimento',
        'CONTEUDO':'robot_revisar_conteudo_empreendimento','FONTE':'robot_registrar_evidencia_comercial',
        'DUPLIC':'robot_validar_agrupamento','POLITICA':'Django Admin: aprovacao humana da politica'}
    issues=[{'codigo':i,'severidade':'impeditiva','ferramenta':next((v for k,v in tools.items() if k in str(i)),'robot_editar_imovel')} for i in validation['pendencias']]
    row=stock_row(p)
    grouping=grouping_check(p)
    for code in grouping['pendencias']:
        if code!='UNIDADE_DUPLICADA': issues.append({'codigo':code,'severidade':'advertencia','ferramenta':'robot_revisar_agrupamento'})
    if row['disponibilidade'] in ('tabela','sujeita_confirmacao'):
        issues.append({'codigo':'VALORES_E_DISPONIBILIDADE_SUJEITOS_A_CONFIRMACAO','severidade':'advertencia','ferramenta':'robot_revisar_estoque_empreendimento'})
    issues.append({'codigo':'DIAGNOSTICO_NAO_AUTORIZA_PUBLICACAO','severidade':'informativa','ferramenta':'robot_validar_publicacao'})
    return {'imovel_id':p.pk,'grupo':p.grupo_publicacao,'cadastro':AdminPropertySerializer(p,context=context).data,
        'comercial':row,'galeria':validation['galeria'],'agrupamento':grouping,
        'conteudo':content_check(p) if p.grupo_publicacao else {'aplicavel':False},'elegivel':validation['valido'],'pendencias':issues}


def simulation(p,context):
    from .catalog_api import publication_check
    members=list(group_members(p))
    decisions=[{'imovel_id':x.pk,**publication_check(x,context)} for x in members if x.status=='rascunho']
    eligible={x['imovel_id'] for x in decisions if x['valido']}
    before=[x for x in members if x.status=='publicado' and not PublicationGroups.explicitly_unavailable(x)]
    after=before+[x for x in members if x.pk in eligible]
    def summary(rows):
        values=[x.valor for x in rows if x.valor]
        return {'anuncios':1 if p.grupo_publicacao and rows else len(rows),'preco_inicial':str(min(values)) if values else None,
            'areas':{f:{'min':str(min(v)),'max':str(max(v))} for f in ('area_total','area_privativa','area_informada') if (v:=[getattr(x,f) for x in rows if getattr(x,f)])}}
    return {'antes':summary(before),'depois':summary(after),'unidades_adicionadas':sorted(eligible),'unidades':decisions,
        'agrupamento':grouping_check(p),'somente_simulacao':True}


def task_data(task):
    return {'id':str(task.pk),'imovel_id':task.property_id,'grupo':task.group,'origem':task.source,
        'tipo':task.kind,'prioridade':task.priority,'estado':task.state,'etapa_atual':task.state,'tentativas':task.attempts,
        'progresso':task.progress,'logs':task.logs,'resultado':task.result,'falha':task.failure,
        'criado_em':task.created_at,'iniciado_em':task.started_at,'concluido_em':task.completed_at}


def read_operation(operation,data,context):
    if operation=='politicas':
        return {'aprovacao':'reservada a superusuario no Django Admin; propostas nao alteram regras',
            'perfis':list(PublicationValidationProfile.objects.values())}
    if operation in ('pendencias','elegiveis'):
        page=int(data.get('pagina',1));require(page>0,'Página deve ser positiva.')
        from .catalog_api import publication_check
        ids=[p.pk for p in Property.objects.filter(status='rascunho').order_by('pk').iterator()
             if publication_check(p,context)['valido']==(operation=='elegiveis')]
        results=[diagnosis(p,context) for p in Property.objects.filter(pk__in=ids[(page-1)*10:page*10]).order_by('pk')]
        return {'total':len(ids),'pagina':page,'results':results}
    if operation=='fila':
        q=CatalogQueue.objects.filter(name='catalog').first()
        page=int(data.get('pagina',1));require(page>0,'Página deve ser positiva.')
        tasks=CatalogTask.objects.all()
        return {'pausada':q.paused if q else True,'concorrencia':1,'ativa':str(q.current_task_id) if q and q.current_task_id else None,
            'total':tasks.count(),'pagina':page,'results':[task_data(t) for t in tasks[(page-1)*20:page*20]]}
    if operation=='tarefa':
        from uuid import UUID
        try: task_id=UUID(str(data.get('tarefa_id')))
        except ValueError: raise ValidationError('ID de tarefa inválido.')
        return task_data(get_object_or_404(CatalogTask,pk=task_id))
    p=property_for(data)
    if operation=='imagens': return {'imovel_id':p.pk,'imagens':[image_data(i,context) for i in p.imagens.all()]}
    if operation=='visualizar_imagem':
        image=get_object_or_404(PropertyImage,imovel=p,pk=integer(data.get('imagem_id'),'imagem_id'))
        raw,dimensions=image_bytes(image)
        return {'arquivo_base64':base64.b64encode(raw).decode(),'formato':Image.open(BytesIO(raw)).format.lower(),
            'sha256':hashlib.sha256(raw).hexdigest(),**dimensions}
    if operation=='galeria': return gallery_check(p,context)
    if operation=='conteudo':
        content=content_for(p)
        return PublicationContentSerializer(content).data if content else {'grupo_publicacao':p.grupo_publicacao,'existe':False}
    if operation=='validar_conteudo': return content_check(p)
    if operation=='estoque':
        rows=[stock_row(x) for x in group_members(p)]
        return {'catalogadas':len(rows),'confirmadas':sum(r['confirmada_atual'] for r in rows),
            'por_disponibilidade':dict(Counter(r['disponibilidade'] for r in rows)),
            'por_situacao':dict(Counter(r['situacao'] for r in rows)),'unidades':rows}
    if operation=='grupo': return group_data(p,context)
    if operation=='validar_agrupamento': return grouping_check(p)
    if operation=='simular_grupo': return simulation(p,context)
    if operation in ('diagnostico','preparar'):
        result=diagnosis(p,context)
        if operation=='preparar': result={'imovel_id':p.pk,'elegivel':result['elegivel'],'etapas':result['pendencias'],
            'fontes_disponiveis':[evidence_data(e) for e in p.commercial_evidence.all()],'aprova_automaticamente':False}
        return result
    raise ValidationError('Consulta desconhecida.')


def validate_evidence_ids(p,ids):
    require(isinstance(ids,list) and bool(ids) and all(type(i) is int for i in ids),'Informe IDs de evidências documentais registradas.')
    allowed=CommercialEvidence.objects.filter(property__in=group_members(p),pk__in=ids)
    require(allowed.count()==len(set(ids)),'Evidência ausente ou de outro empreendimento.')
    return list(allowed)


def require_draft(p):
    require(p.status=='rascunho','Despublique antes de alterar conteúdo pelo MCP.')


def mutate(operation,data,user,context):
    """Runs under CatalogMutex and atomic audit in CatalogViewSet."""
    if operation in {'adicionar_fila','adicionar_lote','priorizar_tarefa','pausar_fila','retomar_fila','cancelar_tarefa','reprocessar_tarefa'}:
        from .catalog_queue import mutate_queue
        return mutate_queue(operation,data,user)
    p=property_for(data)
    before=snapshot(p,context)
    if operation=='publicar_grupo': before['grupo']=group_data(p,context)
    result={}
    if operation in ('editar_imagem','reordenar_imagens','definir_capa','revisar_imagem','remover_imagem'):
        require_draft(p);images=p.imagens.all()
        if operation=='reordenar_imagens':
            ids=data.get('imagem_ids')
            require(isinstance(ids,list) and all(type(i) is int for i in ids) and len(ids)==len(set(ids)) and set(ids)==set(images.values_list('pk',flat=True)),'Informe cada imagem exatamente uma vez.')
            ranks=[ORDER.get(images.get(pk=i).categoria,9) for i in ids]
            require(ranks==sorted(ranks),'Ordem deve seguir apresentação, lazer/infraestrutura e internos.')
            for n,i in enumerate(ids): images.filter(pk=i).update(ordem=n)
        else:
            image=get_object_or_404(images,pk=integer(data.get('imagem_id'),'imagem_id'))
            if operation=='remover_imagem':
                require(bool(str(data.get('motivo','')).strip()),'Informe o motivo da remoção.')
                image.delete()  # Bytes retained for audit/backup, not exposed as private review data.
            elif operation=='definir_capa':
                raw,_=image_bytes(image);config,_=policy_for(p)
                cover=config['capa'] if config else ['fachada']
                require(not image.vistoria_pendente and image.categoria in cover and image.conteudo_sha256==hashlib.sha256(raw).hexdigest(),'Capa exige imagem íntegra e revisada de categoria compatível.')
                images.update(imagem_capa=False);image.imagem_capa=True;image.save()
            elif operation=='editar_imagem':
                fields=data.get('campos',{})
                require(isinstance(fields,dict) and set(fields)<= {'categoria','legenda','ordem','imagem_capa'},'Campos de imagem inválidos.')
                if 'categoria' in fields:
                    require(fields['categoria'] in CATEGORIES,'Categoria inválida.')
                    if image.categoria!=fields['categoria']: image.vistoria_pendente=True
                    image.categoria=fields['categoria']
                serializer=PropertyImageSerializer(image,data={k:v for k,v in fields.items() if k!='categoria'},partial=True,context=context)
                serializer.is_valid(raise_exception=True)
                if serializer.validated_data.get('imagem_capa'):
                    require(not image.vistoria_pendente and image.categoria in (policy_for(p)[0] or {'capa':['fachada']})['capa'],'Revise antes de escolher a capa.')
                    raw,_=image_bytes(image)
                    require(hashlib.sha256(raw).hexdigest()==image.conteudo_sha256,'Hash de imagem divergente.')
                    images.update(imagem_capa=False)
                serializer.save()
            else:
                require(data.get('resultado') in ('aprovada','rejeitada'),'Resultado deve ser aprovada ou rejeitada.')
                require(data.get('categoria') in CATEGORIES,'Categoria inválida.')
                require(isinstance(data.get('evidencias'),list) and bool(data['evidencias']) and all(isinstance(e,dict) and e.get('referencia') for e in data['evidencias']),'Informe evidências da correspondência visual.')
                raw,_=image_bytes(image);sha=hashlib.sha256(raw).hexdigest()
                require(data.get('sha256')==sha,'Informe SHA256 dos bytes efetivamente visualizados.')
                require(not image.conteudo_sha256 or image.conteudo_sha256==sha,'Conteúdo diverge do hash de origem; reanexe a imagem correta.')
                require(not images.exclude(pk=image.pk).filter(conteudo_sha256=sha).exists(),'Imagem duplicada na galeria; remova a duplicata antes de revisar.')
                approved=data['resultado']=='aprovada'
                require(not approved or data.get('correspondencia') is True,'Confirme correspondência da imagem.')
                require(not approved or data['categoria'] in ORDER,'Plantas, documentos e imagens inadequadas não são fotos publicáveis.')
                image.categoria=data['categoria'];image.conteudo_sha256=sha;image.vistoria_pendente=not approved
                image.vistoria={'resultado':data['resultado'],'responsavel':user.pk,'agente':data.get('agente',''),
                    'data':timezone.now().isoformat(),'sha256':sha,'correspondencia':data.get('correspondencia') is True,
                    'observacoes':str(data.get('observacoes','')),'evidencias':data['evidencias']}
                image.save()
    elif operation in ('editar_conteudo','revisar_conteudo'):
        require(p.grupo_publicacao,'Conteúdo compartilhado exige grupo.')
        require(not group_members(p).filter(status='publicado').exists(),'Despublique unidades antes de alterar conteúdo compartilhado.')
        content=content_for(p) or PublicationContent(grupo_publicacao=p.grupo_publicacao)
        if operation=='editar_conteudo':
            fields=data.get('campos',{})
            allowed={'titulo','descricao','caracteristicas','diferenciais','infraestrutura','localizacao','descricao_fonte','fontes'}
            require(isinstance(fields,dict) and set(fields)<=allowed,'Campos de conteúdo inválidos.')
            for f in ('caracteristicas','diferenciais','infraestrutura'):
                if f in fields: require(isinstance(fields[f],list) and all(isinstance(x,str) for x in fields[f]),f'{f} deve ser lista de textos.')
            if 'fontes' in fields: validate_evidence_ids(p,fields['fontes'])
            serializer=PublicationContentSerializer(content,data=fields,partial=True);serializer.is_valid(raise_exception=True)
            serializer.save(descricao_aprovada=False,versao=content.versao+1,revisado_por=None,revisado_em=None,revisao={})
        else:
            require(content.pk,'Cadastre conteúdo antes de revisar.')
            require(data.get('versao')==content.versao,'Versão desatualizada.')
            sources=validate_evidence_ids(p,data.get('evidencia_ids'))
            approved=data.get('resultado','aprovado')=='aprovado'
            require(data.get('resultado','aprovado') in ('aprovado','rejeitado'),'Resultado de revisão inválido.')
            require(not approved or (data.get('correspondencia_fontes') is True and data.get('sem_contradicoes') is True and data.get('sem_afirmacoes_sem_fonte') is True),'Confirme correspondência documental, ausência de contradições e fundamentação.')
            require(set(content.fontes)<=set(e.pk for e in sources),'Revise todas as fontes do conteúdo.')
            require(any(e.sha256==content.descricao_fonte.get('sha256') for e in sources),'Fonte da descrição não corresponde às evidências revisadas.')
            content.revisao={'versao':content.versao,'evidencias':[e.pk for e in sources],
                'correspondencia_fontes':approved,'sem_contradicoes':data.get('sem_contradicoes') is True,
                'sem_afirmacoes_sem_fonte':data.get('sem_afirmacoes_sem_fonte') is True,'resultado':'aprovado' if approved else 'rejeitado',
                'observacoes':str(data.get('observacoes',''))}
            require(approved or content.revisao['observacoes'],'Rejeição exige observações.')
            content.revisado_por=user;content.revisado_em=timezone.now();content.descricao_aprovada=approved
            content.full_clean();content.save()
            if approved:
                check=content_check(p);require(check['valido'],check)
    elif operation=='registrar_evidencia':
        source=data.get('origem');reference=data.get('arquivo_ref');sha=data.get('sha256');locator=data.get('localizador')
        require(isinstance(source,str) and 0<len(source)<=300 and isinstance(reference,str) and 0<len(reference)<=1000,'Informe origem e referência documental.')
        require(isinstance(sha,str) and re.fullmatch('[a-f0-9]{64}',sha),'SHA256 documental obrigatório.')
        require(isinstance(locator,dict) and bool(locator.get('pagina') or locator.get('linha')),'Informe página ou linha da fonte.')
        try:
            date=parse_date(str(data.get('data_referencia','')))
            until=parse_datetime(str(data.get('valido_ate',''))) if data.get('valido_ate') else None
        except ValueError:
            raise ValidationError('Data ou vigência inválida.')
        require(date and date<=timezone.localdate(),'Data inválida ou futura.')
        require(not data.get('valido_ate') or until,'Vigência inválida.')
        require(not until or timezone.is_aware(until),'Vigência deve incluir fuso horário.')
        extracted=data.get('informacoes',{});require(isinstance(extracted,dict) and bool(extracted),'Informe dados extraídos da fonte.')
        document=None
        if data.get('documento_id'):
            from apps.robot.models import TableImport
            from uuid import UUID
            try: document_id=UUID(str(data['documento_id']))
            except ValueError: raise ValidationError('documento_id deve ser UUID.')
            document=get_object_or_404(TableImport,pk=document_id);require(document.content_sha256==sha,'Hash diverge do documento privado.')
        e=CommercialEvidence.objects.create(property=p,source=source,reference=reference,sha256=sha,document=document,
            reference_date=date,valid_until=until,locator=locator,extracted=extracted,created_by=user)
        result=evidence_data(e)
    elif operation=='revisar_estoque':
        require_draft(p);e=validate_evidence_ids(p,[integer(data.get('evidencia_id'),'evidencia_id')])[0]
        availability=data.get('disponibilidade');situation=data.get('situacao','desconhecida')
        require(availability in dict(CommercialReview._meta.get_field('availability').choices),'Disponibilidade inválida.')
        require(situation in dict(CommercialReview._meta.get_field('situation').choices),'Situação inválida.')
        require(data.get('correspondencia_unidade') is True,'Confirme identidade da unidade na fonte.')
        for field in ('unidade','empreendimento'):
            if e.extracted.get(field):
                require(normalized(e.extracted[field])==normalized(getattr(p,field)),f'{field} diverge da evidência comercial.')
        if availability=='confirmada':
            require(situation=='disponivel' and e.valid_until and e.valid_until>timezone.now(),'Confirmação exige evidência vigente.')
            require(e.extracted.get('disponibilidade_confirmada') is True,'Tabela sem confirmação explícita não comprova disponibilidade atual.')
        require(situation not in ('vendida','alugada','reservada') or availability=='indisponivel','Vendida/alugada/reservada deve ser indisponível.')
        resolution={}
        requested=data.get('pendencias_resolvidas',[])
        require(isinstance(requested,list),'pendencias_resolvidas deve ser lista.')
        if requested:
            origin=PublicationGroups.latest_origin(p)
            require(origin and origin.reviewed,'Revise explicitamente a linha de extração antes de resolver suas pendências.')
            resolution={'unidade_fonte_id':origin.pk,'pendencias':{}}
            for item in requested:
                require(isinstance(item,dict) and item.get('codigo') in origin.warnings and item.get('motivo') and
                        isinstance(item.get('campos'),list) and bool(item['campos']),'Informe código original, motivo e campos comprovados.')
                values={}
                if item['codigo'].startswith('CAMPO_PENDENTE:'):
                    require(item['codigo'].split(':',1)[1] in item['campos'],'A resolução deve comprovar o campo pendente original.')
                if 'DISPONIBIL' in item['codigo'] or 'VIGENCIA' in item['codigo']:
                    config,_=policy_for(p)
                    require(availability=='confirmada' or (config and config['estoque']=='referencia_documentada' and availability in ('tabela','sujeita_confirmacao')),'Pendência comercial exige disponibilidade comprovada ou política aprovada de referência documental.')
                for field in item['campos']:
                    require(field in AdminPropertySerializer().fields and field in e.extracted,'Campo sem fundamento na evidência.')
                    value=getattr(p,field,None)
                    from decimal import Decimal,InvalidOperation
                    try:
                        same=Decimal(str(value))==Decimal(str(e.extracted[field])) if field in ('valor','area_total','area_privativa','area_informada','valor_condominio','valor_iptu') else normalized(str(value))==normalized(str(e.extracted[field]))
                    except InvalidOperation: same=False
                    require(same,f'{field} diverge da fonte.')
                    values[field]=str(value)
                resolution['pendencias'][item['codigo']]={'motivo':item['motivo'],'valores':values,'evidencia_id':e.pk}
        CommercialReview.objects.update_or_create(property=p,defaults={'evidence':e,'availability':availability,
            'situation':situation,'reviewed_by':user,'notes':str(data.get('observacoes','')),'source_resolution':resolution})
        if p.grupo_publicacao:
            rows=[stock_row(x) for x in group_members(p)];content=content_for(p)
            if content:
                content.estoque_aprovado=all(r['confirmada_atual'] or r['disponibilidade']=='indisponivel' for r in rows)
                content.unidades_disponiveis=sum(r['confirmada_atual'] for r in rows)
                content.estoque_fonte_sha256=e.sha256;content.estoque_conferido_em=timezone.now()
                expirations=[r['evidencia']['valido_ate'] for r in rows if r['confirmada_atual']]
                content.estoque_valido_ate=min(parse_datetime(x) for x in expirations) if expirations else e.valid_until
                content.save()
        result=stock_row(p)
    elif operation=='atualizar_comercial':
        require_draft(p);e=validate_evidence_ids(p,[integer(data.get('evidencia_id'),'evidencia_id')])[0]
        fields=data.get('campos',{})
        require(isinstance(fields,dict) and bool(fields) and set(fields)<= {'valor','area_total','area_privativa','area_informada','valor_condominio','valor_iptu','condicoes_comerciais'},'Campos comerciais inválidos.')
        from decimal import Decimal,InvalidOperation
        for k,v in fields.items():
            expected=e.extracted.get(k)
            try: equal=Decimal(str(expected))==Decimal(str(v)) if k!='condicoes_comerciais' else expected==v
            except (InvalidOperation,TypeError): equal=False
            require(equal,f'{k} diverge da evidência.')
        serializer=AdminPropertySerializer(p,data=fields,partial=True,context=context);serializer.is_valid(raise_exception=True)
        serializer.save(referencia_comercial_em=e.reference_date)
        CommercialReview.objects.filter(property=p).update(availability='sujeita_confirmacao')
    elif operation=='revisar_agrupamento':
        require_draft(p);target=property_for({'imovel_id':data.get('imovel_destino_id')})
        require(data.get('confirmar_identidade') is True and p.pk!=target.pk,'Confirme identidade do empreendimento destino.')
        sources=validate_evidence_ids(p,data.get('evidencia_ids'))
        require(bool(target.empreendimento and (target.origem_comercial or target.construtora)),'Destino sem identidade completa.')
        require(p.cidade_busca==target.cidade_busca and p.uf==target.uf and p.finalidade==target.finalidade,'Cidade/UF/finalidade divergentes.')
        old_group=p.grupo_publicacao;fields={k:getattr(target,k) for k in ('empreendimento','origem_comercial','construtora')};fields['agrupar_publicacao']=True
        serializer=AdminPropertySerializer(p,data=fields,partial=True,context=context);serializer.is_valid(raise_exception=True)
        from .catalog_api import duplicates
        require(not duplicates({**vars(p),**fields},p.pk).exists(),'Unidade já existe no destino.')
        serializer.save()
        result={'grupo_anterior':old_group,'grupo_atual':p.grupo_publicacao,'evidencias':[x.pk for x in sources]}
    elif operation=='publicar_grupo':
        from .catalog_api import publication_check
        require(p.grupo_publicacao,'Publicação em lote exige grupo.')
        require(data.get('confirmar') is True,'Confirme após simular a publicação.')
        decisions=[]
        for member in group_members(p).select_for_update():
            if member.status!='rascunho': decisions.append({'imovel_id':member.pk,'resultado':'preservado','status':member.status});continue
            check=publication_check(member,context)
            if check['valido']:
                materialize_gallery(member,context)
                serializer=AdminPropertySerializer(member,data={'status':'publicado'},partial=True,context=context);serializer.is_valid(raise_exception=True);serializer.save()
                decisions.append({'imovel_id':member.pk,'resultado':'publicado'})
            else:
                rejected=any(code in check['pendencias'] for code in ('UNIDADE_NAO_DISPONIVEL','DUPLICIDADE_DE_UNIDADE'))
                decisions.append({'imovel_id':member.pk,'resultado':'rejeitado' if rejected else 'pendente','pendencias':check['pendencias']})
        result={'unidades':decisions,'parcial':any(x['resultado']=='publicado' for x in decisions) and any(x['resultado'] in ('pendente','rejeitado') for x in decisions),
            **{label:[x for x in decisions if x['resultado']==state] for label,state in
                [('publicadas','publicado'),('pendentes','pendente'),('rejeitadas','rejeitado'),('preservadas','preservado')]}}
    else: raise ValidationError('Operação desconhecida.')
    p.refresh_from_db();after=snapshot(p,context)
    if operation=='publicar_grupo': after['grupo']=group_data(p,context)
    return {'antes':before,'depois':after,'resultado':result or after,
        'recurso':f'grupo:{p.grupo_publicacao}' if operation=='publicar_grupo' else f'imovel:{p.pk}','imovel_id':p.pk}
