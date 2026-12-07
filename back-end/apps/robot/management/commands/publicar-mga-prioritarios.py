"""Complete reviewed common galleries and apply the existing MGA contract."""
import hashlib
import importlib
import json
from pathlib import Path
from copy import deepcopy
import httpx
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from apps.robot.local_api import RobotApiClient
from apps.robot.drive import drive_service, execute
from apps.robot.gallery_repair import signature
from apps.robot.publication_readiness import evaluate_mga, identity


class Command(BaseCommand):
    help = 'Publica rascunhos Soho/Lumini pela política MGA aprovada, após completar mídia revisada.'

    def add_arguments(self, parser):
        parser.add_argument('--input-report', type=Path, required=True)
        parser.add_argument('--preparacao', type=Path, required=True)
        parser.add_argument('--projeto', choices=['Soho','Lumini'], action='append', required=True)
        parser.add_argument('--output', type=Path, required=True)
        parser.add_argument('--auth-file', type=Path, default=Path('back-end/reports/fontes/api-auth.json'))
        parser.add_argument('--api-url', default='https://servenegociosimobiliarios.com.br')
        parser.add_argument('--aplicar', action='store_true')

    def handle(self, **options):
        prep=options['preparacao']; base=options['api_url']
        protected=[options['input_report'],options['auth_file'],prep/'antes.json',prep/'novas-imagens.json',
                   prep/'revisao-original.json',prep/'inventario-atual.json',prep/'vistoria-remota.json']
        if options['output'].resolve() in [path.resolve() for path in protected]:
            raise CommandError('O relatório não pode sobrescrever as evidências de entrada.')
        def read(path):return json.loads(path.read_text(encoding='utf-8'))
        utility=importlib.import_module('apps.robot.management.commands.publicar-prontos').Command
        write=importlib.import_module('apps.robot.management.commands.extrair-fontes').Command.write_report
        before=read(prep/'antes.json'); assets=read(prep/'novas-imagens.json')
        review={str(p['id']):p for p in read(prep/'revisao-original.json')}
        if (any(p.get('approved') is not True for p in review.values()) or
                any(a.get('approved') is not True for a in assets)):
            raise CommandError('Mídias precisam de vistoria explícita antes da execução.')
        reviewed_path=prep/'vistoria-remota.json'
        if reviewed_path.exists():review.update(read(reviewed_path))
        report={'started_at':timezone.now().isoformat(),'mode':'apply' if options['aplicar'] else 'preview',
                'policy':'mga-publication-1.1','items':[],'published':0,'photos_added':0,'errors':[]}
        write(options['output'],report)
        service=drive_service()
        inventory=read(prep/'inventario-atual.json')
        extraction=read(options['input_report'])
        sources={}
        for doc in extraction['documents']:
            if doc['source']!='BASE-02' or doc.get('project') not in options['projeto']:continue
            result=read(Path(doc['evidence_file']))
            item=next(f for f in inventory['files'] if f['id']==doc['file_id'])
            metadata=execute(service.files().get(fileId=doc['file_id'],fields='id,name,md5Checksum,parents,trashed',supportsAllDrives=True))
            parents=metadata.get('parents')
            if parents is None:
                # Public Drive metadata may hide parents. Confirm membership by
                # listing the known table folder, rather than guessing ancestry.
                response=execute(service.files().list(q=f"'{item['folder_id']}' in parents and trashed = false",
                    fields='files(id),nextPageToken',pageSize=1000,supportsAllDrives=True,includeItemsFromAllDrives=True))
                membership=any(f['id']==doc['file_id'] for f in response.get('files',[]))
            else:
                membership=item['folder_id'] in parents
            local=next((p for p in Path('back-end/reports/fontes/input').glob(doc['file_id']+'-*')
                        if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==result['content_sha256']),None)
            verified=(local is not None and not metadata.get('trashed') and metadata['name']==item['name']
                      and membership and
                      hashlib.md5(local.read_bytes()).hexdigest()==metadata.get('md5Checksum'))
            sources[doc['project']]={'result':result,'verified':verified,'file_id':doc['file_id']}
        client=RobotApiClient(base,auth_file=options['auth_file'])
        def get(identifier):
            response=client.get(f'/api/admin/imoveis/{identifier}/');response.raise_for_status();return response.json()
        def guard(expected):
            fresh=get(expected['id'])
            if fresh['status']!='rascunho' or signature(fresh)!=signature(expected) or any(fresh.get(k)!=expected.get(k) for k in
                    ('valor','unidade','empreendimento','tipo','finalidade','cidade','bairro','logradouro','area_informada')):
                raise ValueError('Cadastro alterado durante a conferência')
            return fresh
        try:
            for original in sorted(before,key=lambda r:(r['empreendimento']!='Soho',r['id'])):
                project=original['empreendimento']
                if project not in options['projeto']:continue
                remote=get(original['id'])
                if remote['status']!='rascunho':
                    report['items'].append({'id':remote['id'],'decision':'status_preservado'});continue
                guard(original)
                source=sources.get(project,{})
                matches=[u for u in source.get('result',{}).get('units',[]) if identity(u['fields'])==identity(remote)]
                entry={'id':remote['id'],'project':project,'unit':remote['unidade'],'published':False}
                report['items'].append(entry)
                if len(matches)!=1:
                    entry['issues']=['UNIDADE_FORA_DA_TABELA_ATUAL' if not matches else 'DUPLICIDADE_NA_TABELA'];write(options['output'],report);continue
                unit=matches[0]
                available=[a for a in assets if a['project']==project and a.get('scope')=='project-common-areas']
                missing=max(0,6-len(remote['imagens']))
                predicted=deepcopy(remote); predicted_review=deepcopy(review)
                current_hashes={review.get(str(p['id']),{}).get('sha256') for p in remote['imagens']}
                additions=[]
                for asset in available:
                    if asset['sha256'] in current_hashes:continue
                    if len(additions)==missing:break
                    additions.append(asset);current_hashes.add(asset['sha256'])
                    fake={'id':-len(additions),'imagem':'https://review.invalid/media/planned.jpg','legenda':'Área de lazer',
                          'categoria':'','ordem':len(predicted['imagens']),'imagem_capa':False}
                    predicted['imagens'].append(fake)
                    predicted_review[str(fake['id'])]={'approved':True,'url':fake['imagem'],'sha256':asset['sha256']}
                audit=evaluate_mga(unit,predicted,source_verified=source.get('verified',False),media_review=predicted_review,current_admin=True)
                entry.update(eligible=audit['eligible'],issues=audit['issues'],planned_photos=len(additions),source_file_id=source.get('file_id'))
                write(options['output'],report)
                if not options['aplicar'] or not audit['eligible']:continue
                # Originals and their exact metadata were backed up by preparation.
                for photo in remote['imagens']:
                    approved=review.get(str(photo['id']),{})
                    if approved.get('project')!=project or approved.get('url')!=photo['imagem']:
                        raise ValueError('Vistoria não corresponde ao projeto/URL')
                    response=httpx.get(photo['imagem'],timeout=30);response.raise_for_status()
                    if hashlib.sha256(response.content).hexdigest()!=approved['sha256']:
                        raise ValueError('Imagem original alterada')
                for asset in additions:
                    guard(remote)
                    content=Path(asset['upload_path']).read_bytes()
                    expected=Path(asset['expected_path']).read_bytes()
                    if hashlib.sha256(expected).hexdigest()!=asset['sha256']:
                        raise ValueError('Acervo revisado alterado')
                    response=client.post(f"/api/admin/imoveis/{remote['id']}/imagens/",
                        files={'imagens':('area-comum.jpg',content,'image/jpeg')},
                        data={'legenda':'Área de lazer','ordem':str(len(remote['imagens'])),'imagem_capa':'false'})
                    response.raise_for_status();new=response.json()
                    if len(new)!=1:raise ValueError('Upload não confirmou uma imagem')
                    photo=new[0]
                    fetched=httpx.get(photo['imagem'],timeout=30);fetched.raise_for_status()
                    if hashlib.sha256(fetched.content).hexdigest()!=asset['sha256']:
                        raise ValueError('Bytes publicados diferem da imagem revisada')
                    review[str(photo['id'])]={'id':photo['id'],'url':photo['imagem'],'sha256':asset['sha256'],
                        'approved':True,'project':project,'scope':'project-common-areas','source_drive_id':asset['source_id']}
                    remote['imagens'].append(photo);report['photos_added']+=1
                    entry.setdefault('new_photo_ids',[]).append(photo['id'])
                    write(reviewed_path,review);write(options['output'],report)
                fresh=guard(remote)
                final=evaluate_mga(unit,fresh,source_verified=source['verified'],media_review=review,current_admin=True)
                if not final['eligible']:raise ValueError('Pré-publicação final divergiu')
                entry['before']={k:fresh.get(k) for k in ('id','status','titulo','descricao','valor','area_informada')}
                write(options['output'],report)
                patch={'status':'publicado',**final['public_copy']}
                try:
                    response=client.patch(f"/api/admin/imoveis/{remote['id']}/",json=patch)
                    response.raise_for_status()
                    if response.json().get('status')!='publicado' or not utility.verify_public(remote['id'],base,review):
                        raise ValueError('Verificação pública falhou')
                except Exception:
                    current=get(remote['id'])
                    if all(current.get(k)==v for k,v in patch.items()):
                        rollback=client.patch(f"/api/admin/imoveis/{remote['id']}/",json={'status':'rascunho'})
                        entry['rolled_back']=rollback.status_code==200
                    write(options['output'],report)
                    raise
                entry['published']=True;report['published']+=1
                write(options['output'],report)
                self.stdout.write(f"Publicado {project} {remote['unidade']} (ID {remote['id']}).")
        except Exception as exc:
            report['errors'].append({'type':type(exc).__name__})
            raise CommandError('Lote interrompido; consulte relatório e backups.') from None
        finally:
            report['finished_at']=timezone.now().isoformat();write(options['output'],report);client.close()
        self.stdout.write(f"{report['published']} publicados; {report['photos_added']} imagens adicionadas.")
