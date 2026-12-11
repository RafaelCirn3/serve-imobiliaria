import asyncio
import json
from pathlib import Path
from django.core.management.base import BaseCommand
from apps.robot.mcp_server import create_server


class Command(BaseCommand):
    help = 'Exporta o contrato real de ferramentas MCP, sem chamar a API ou acessar credenciais.'

    def add_arguments(self,parser):
        parser.add_argument('--output',required=True)

    def handle(self,*args,**options):
        async def contract():
            tools=await create_server().list_tools()
            return {'version':'admin-catalog-2','tools_total':len(tools),
                'policy_approval':'human_superuser_django_admin','queue_concurrency':1,
                'tools':[t.model_dump(mode='json',exclude_none=True) for t in tools]}
        path=Path(options['output'])
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(asyncio.run(contract()),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        self.stdout.write(str(path))
