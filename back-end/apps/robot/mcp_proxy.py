"""Expose remote MCP through the existing authenticated API reverse proxy."""
import threading
import httpx
from django.http import HttpResponse
from rest_framework.views import APIView
from rest_framework.response import Response
from apps.common.permissions import IsAdminUserOnly

# One proxy request per process leaves a worker thread for MCP's API requests.
slots=threading.BoundedSemaphore(1)


class RemoteMCPView(APIView):
    permission_classes=[IsAdminUserOnly]

    def post(self,request):return self.forward(request)
    def get(self,request):return self.forward(request)
    def delete(self,request):return self.forward(request)

    def forward(self,request):
        if not slots.acquire(blocking=False):
            return Response({'detail':'MCP ocupado; repita a solicitação.'},status=429,headers={'Retry-After':'2'})
        try:
            headers={key:value for key,value in request.headers.items() if key.lower() in
                ('authorization','accept','content-type','mcp-protocol-version','mcp-session-id','origin')}
            with httpx.Client(timeout=170,follow_redirects=False) as client:
                response=client.request(request.method,'http://mcp:8001/mcp',headers=headers,content=request.body)
            forwarded=HttpResponse(response.content,status=response.status_code,content_type=response.headers.get('content-type','application/json'))
            forwarded['Cache-Control']='no-store'
            for key in ('mcp-session-id','www-authenticate'):
                if key in response.headers:forwarded[key]=response.headers[key]
            return forwarded
        except httpx.HTTPError:
            return Response({'detail':'Serviço MCP temporariamente indisponível.'},status=503)
        finally:slots.release()
