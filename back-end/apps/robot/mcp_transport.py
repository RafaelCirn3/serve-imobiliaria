"""Authenticated remote MCP. Every request uses the caller's own staff JWT."""
import os
from .mcp_auth_context import incoming_token


def valid_staff(token):
    from rest_framework_simplejwt.authentication import JWTAuthentication
    from rest_framework.exceptions import APIException
    try:
        auth=JWTAuthentication()
        user=auth.get_user(auth.get_validated_token(token))
        return user.is_active and user.is_staff
    except (APIException,ValueError):
        return False


class StaffJWTMiddleware:
    def __init__(self,app):self.app=app

    async def __call__(self,scope,receive,send):
        if scope['type']!='http':return await self.app(scope,receive,send)
        from asgiref.sync import sync_to_async
        headers=dict(scope.get('headers',[]))
        authorization=headers.get(b'authorization',b'').decode('latin1')
        token=authorization[7:] if authorization.startswith('Bearer ') else ''
        if not token or not await sync_to_async(valid_staff,thread_sensitive=True)(token):
            await send({'type':'http.response.start','status':401,'headers':[(b'content-type',b'application/json'),(b'www-authenticate',b'Bearer')]})
            return await send({'type':'http.response.body','body':b'{"detail":"Staff bearer token required."}'})
        marker=incoming_token.set(token)
        try:await self.app(scope,receive,send)
        finally:incoming_token.reset(marker)


def run_http(server):
    os.environ['SERVE_MCP_HTTP']='1'
    os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
    import django
    django.setup()
    import uvicorn
    uvicorn.run(StaffJWTMiddleware(server.streamable_http_app()),host='0.0.0.0',port=int(os.environ.get('SERVE_MCP_PORT','8001')),access_log=False)
