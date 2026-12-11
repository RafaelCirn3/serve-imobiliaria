from django.db import migrations


def seed(apps,schema_editor):
    Profile=apps.get_model('properties','PublicationValidationProfile')
    shared={'agrupamento':'qualquer','min_fotos':6,'max_fotos':10,'categorias':['fachada','lazer','internos'],
            'capa':['fachada'],'estoque':'confirmado','conteudo_compartilhado':False}
    profiles=[('individual-v1','Proposta: imóveis individuais e usados; não exige estoque coletivo.',
        {**shared,'tipos':['apartamento','casa','flat','studio','cobertura','comercial','novo','pronto'],'agrupamento':'individual'}),
        ('terreno-v1','Proposta: terrenos/lotes com fotos do lote, acesso e infraestrutura; sem exigência de interiores.',
        {**shared,'tipos':['terreno','lote'],'agrupamento':'individual','min_fotos':3,
         'categorias':['lote','acesso','infraestrutura'],'capa':['lote']}),
        ('empreendimento-v1','Proposta: conteúdo compartilhado aprovado e revisão comercial por unidade.',
        {**shared,'tipos':['apartamento','casa','flat','studio','cobertura','lancamento','em_construcao','novo','pronto','condominio'],
         'agrupamento':'grupo','conteudo_compartilhado':True})]
    for code,description,config in profiles:
        Profile.objects.get_or_create(code=code,defaults={'description':description,'config':config,'approved':False})


class Migration(migrations.Migration):
    dependencies=[('properties','0018_catalogoperation_agent_and_more')]
    operations=[migrations.RunPython(seed,migrations.RunPython.noop)]
