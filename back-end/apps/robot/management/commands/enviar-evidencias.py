"""Stage saved audited source evidence on the server; never import or publish."""
import importlib
import json
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand,CommandError
from apps.robot.local_api import RobotApiClient,RobotApiError


class Command(BaseCommand):
    help='Envia evidências conciliadas ao estágio privado da API, sem criar imóveis ou publicar.'

    def add_arguments(self,parser):
        parser.add_argument('--input-report',type=Path,required=True)
        parser.add_argument('--output',type=Path,required=True)
        parser.add_argument('--api-url',required=True)
        parser.add_argument('--auth-file',type=Path,default=settings.BASE_DIR/'reports/fontes/api-auth.json')
        parser.add_argument('--aplicar',action='store_true')

    def handle(self,*args,**options):
        replay=importlib.import_module('apps.robot.management.commands.reprocessar-fontes')
        write=importlib.import_module('apps.robot.management.commands.extrair-fontes').Command.write_report
        original=options['input_report'].resolve();output=options['output'].resolve()
        if original==output:raise CommandError('A saída não pode substituir a entrada.')
        baseline=json.loads(original.read_text(encoding='utf-8'))
        sources={s['code']:s['folder_id'] for s in baseline['sources']}
        prepared=[]
        for row in baseline['documents']:
            path=replay.evidence_path(row['evidence_file'],original)
            if path==output:raise CommandError('A saída não pode substituir evidência.')
            result=json.loads(path.read_text(encoding='utf-8'))
            result['pages']=[{k:p[k] for k in ('number','method','text','width','height')} for p in result['pages']]
            prepared.append((row,{'source_folder_id':sources[row['source']],'drive_file_id':row['file_id'],'result':result}))
        report={'mode':'apply' if options['aplicar'] else 'preview','documents':[],'errors':[],
                'staged_units':0,'imported':0,'published':0}
        client=RobotApiClient(options['api_url'],auth_file=options['auth_file']) if options['aplicar'] else None
        try:
            for row,payload in prepared:
                item={'source':row['source'],'file_id':row['file_id'],'units':len(payload['result']['units'])}
                report['documents'].append(item)
                if client:
                    response=client.post('/api/admin/robot/extracoes/resultado-local/',json=payload)
                    item['http']=response.status_code
                    if response.status_code in (200,201):
                        data=response.json();item.update(extraction_id=data['id'],created=response.status_code==201)
                        report['staged_units']+=len(data['units'])
                    else:report['errors'].append({'file_id':row['file_id'],'http':response.status_code})
                write(output,report)
                self.stdout.write(f"{row['source']}: {item['units']} candidatos; HTTP {item.get('http','preview')}")
        finally:
            if client:client.close()
        if report['errors']:raise CommandError(f"{len(report['errors'])} falhas; consulte o comprovante.")
        self.stdout.write(f"{len(prepared)} documentos, {report['staged_units']} candidatos no servidor; zero importações/publicações.")
