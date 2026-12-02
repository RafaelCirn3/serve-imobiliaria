from django.db import migrations
from hashlib import sha256
from apps.robot.profiles import normalize

def rekey(apps, schema_editor, reverse=False):
    Identity = apps.get_model("robot", "ImportedUnitIdentity")
    alias = schema_editor.connection.alias
    rows = list(Identity.objects.using(alias).select_related("property"))
    keys = []
    for row in rows:
        p = row.property
        values = [getattr(p, f) or "" for f in ("empreendimento", "cidade", "tipo", "finalidade", "torre", "unidade")]
        if not reverse:
            values.insert(0, p.origem_comercial or p.construtora or "")
        keys.append(sha256("|".join(normalize(v) for v in values).encode()).hexdigest())
    if len(set(keys)) != len(keys):
        raise RuntimeError("Identidades comerciais conflitantes; revisar antes de migrar.")
    for row, key in zip(rows, keys):
        row.key = key
    Identity.objects.using(alias).bulk_update(rows, ["key"])

def forward(apps, schema_editor):
    rekey(apps, schema_editor)
    Identity = apps.get_model("robot", "ImportedUnitIdentity")
    Property = apps.get_model("properties", "Property")
    alias = schema_editor.connection.alias
    existing = set(Identity.objects.using(alias).values_list("property_id", flat=True))
    occupied = set(Identity.objects.using(alias).values_list("key", flat=True))
    rows = []
    for p in Property.objects.using(alias).exclude(pk__in=existing).iterator():
        supplier = p.origem_comercial or p.construtora or ""
        if not all((supplier, p.empreendimento, p.cidade, p.unidade, p.tipo, p.finalidade)):
            continue
        if not p.agrupar_publicacao and not p.origem_comercial:
            continue
        values = [supplier] + [getattr(p, f) or "" for f in ("empreendimento", "cidade", "tipo", "finalidade", "torre", "unidade")]
        key = sha256("|".join(normalize(v) for v in values).encode()).hexdigest()
        if key in occupied:
            raise RuntimeError("Identidade comercial duplicada; revisar antes de migrar.")
        occupied.add(key)
        rows.append(Identity(property_id=p.pk, key=key))
    Identity.objects.using(alias).bulk_create(rows)

def backward(apps, schema_editor):
    rekey(apps, schema_editor, True)

class Migration(migrations.Migration):
    dependencies = [("robot", "0007_driveimageasset_propertyimageselection"), ("properties", "0015_consolidate_publications")]
    operations = [migrations.RunPython(forward, backward)]
