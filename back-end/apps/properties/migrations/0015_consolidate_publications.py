from django.db import migrations
from hashlib import sha256
from apps.locations.normalization import normalized

def regroup(apps, schema_editor, reverse=False):
    Property = apps.get_model("properties", "Property")
    alias = schema_editor.connection.alias
    batch = []
    for p in Property.objects.using(alias).all().iterator(chunk_size=500):
        supplier = normalized(p.origem_comercial or p.construtora)
        if reverse:
            fields = ("construtora", "empreendimento", "cidade", "torre", "finalidade", "tipo")
            identity = [normalized(getattr(p, f)) for f in fields]
            valid = p.agrupar_publicacao and p.empreendimento.strip() and p.construtora.strip()
        else:
            identity = [supplier, normalized(p.empreendimento), normalized(p.cidade), normalized(p.finalidade)]
            valid = p.agrupar_publicacao and p.empreendimento.strip() and supplier
        p.grupo_publicacao = sha256("|".join(identity).encode()).hexdigest() if valid else ""
        batch.append(p)
        if len(batch) >= 500:
            Property.objects.using(alias).bulk_update(batch, ["grupo_publicacao"])
            batch.clear()
    if batch:
        Property.objects.using(alias).bulk_update(batch, ["grupo_publicacao"])

def forward(apps, schema_editor):
    regroup(apps, schema_editor)

def backward(apps, schema_editor):
    regroup(apps, schema_editor, reverse=True)

class Migration(migrations.Migration):
    dependencies = [("properties", "0014_alter_property_valor")]
    operations = [migrations.RunPython(forward, backward)]
