"""Historical case audit, without accessing or modifying the live catalog."""
import hashlib
import json
from collections import Counter
from pathlib import Path
from django.core.management.base import BaseCommand

CASES=[('Alteza Condo Resort','alteza',{'rascunho':1}),('SETAI Sandro Barros','setai',{'rascunho':8}),
       ('Mondo','mondo',{'rascunho':5}),('Soho','soho',{'rascunho':1}),('Brisas do Atlântico','brisas',{'publicado':1})]
NEXT=[('Mirai Altiplano','mirai'),('Vita Manaíra','vita'),('Arian Intermares','arian'),('Terreno Praia Bela','praia bela')]


class Command(BaseCommand):
    help='Gera relatório histórico e plano pausado de importação, sem modificar produção.'

    def add_arguments(self,parser):
        for name in ('snapshot','inventory','output'): parser.add_argument('--'+name,required=True)
        parser.add_argument('--current-probe-note',default='Não executada por este comando; leitura histórica somente.')

    def handle(self,*args,**options):
        raw=Path(options['snapshot']).read_bytes();data=json.loads(raw.decode('utf-8-sig'))
        files=json.loads(Path(options['inventory']).read_text(encoding='utf-8-sig'))
        rows=data['results'];cases=[]
        for name,term,expected in CASES:
            matches=[r for r in rows if term in (r.get('titulo','')+' '+r.get('empreendimento','')).casefold()]
            counts=dict(Counter(r['status'] for r in matches))
            cases.append({'caso':name,'registros':len(matches),'estados_observados':counts,'esperado_no_pedido':expected,
                'coerente_com_quantidades_esperadas':all(counts.get(k,0)==v for k,v in expected.items()),
                'homologacao_atual':'pendente de releitura autenticada, documentos e bytes atuais',
                'criterio':'preservar publicados; diagnosticar, revisar fontes e simular antes de publicar'})
        planned=[]
        for name,term in NEXT:
            candidates=[{'fonte':s['code'],'arquivo_id':f.get('id'),'nome':f.get('name')}
                for s in files.get('sources',[]) for f in s.get('files',[]) if term in f.get('name','').casefold()]
            planned.append({'empreendimento':name,'estado':'aguardando_homologacao','prioridade':0,'fontes_candidatas':candidates,
                'operacao_futura':'robot_adicionar_lote_fila','tipo':'importar',
                'pre_requisitos':['confirmar identidade e versão da fonte','extrair e revisar candidatos pela API',
                    'resolver unidade_id real antes de enfileirar','aprovar política aplicável; publicação explícita']})
        report={'version':'catalog-homologation-1','mode':'historical-read-only','snapshot_checked_at':data.get('checked_at'),
            'snapshot_sha256':hashlib.sha256(raw).hexdigest(),'catalog_records':len(rows),'cases':cases,
            'production_modified':False,'current_production_verified':False,'publication_authorized':False,
            'queue_plan':{'paused':True,'tasks_enqueued':0,'items':planned},'current_probe_note':options['current_probe_note'],
            'limits':['snapshot não comprova estoque ou integridade atual de imagens',
                'Brisas exige conciliação do estado descrito com o histórico salvo']}
        target=Path(options['output']);target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        self.stdout.write(str(target))
