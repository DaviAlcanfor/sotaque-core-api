"""Partículas chinesas de tempo e ação (了 过 在 的 吧 呢) entram no fim da trilha."""

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

GROUP = "tempo"
NEW = [
    ("了", "le", "ação concluída ou situação nova"),
    ("过", "guò", "já fez (experiência de vida)"),
    ("在", "zài", "estar fazendo; estar em"),
    ("的", "de", "liga posse e descrição (我的 = meu)"),
    ("吧", "ba", "suaviza convite ou sugestão"),
    ("呢", "ne", "e você? (devolve a pergunta)"),
]


def add(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    glyph_model = apps.get_model("catalog", "Glyph")
    language_model = apps.get_model("catalog", "Language")
    if not language_model.objects.filter(pk="zh").exists():
        return
    position = max(
        glyph_model.objects.filter(language_id="zh").values_list("position", flat=True),
        default=0,
    )
    for symbol, name, hint in NEW:
        if glyph_model.objects.filter(language_id="zh", symbol=symbol).exists():
            continue
        position += 1
        glyph_model.objects.create(
            language_id="zh", position=position, symbol=symbol, name=name, hint_pt=hint, group=GROUP
        )


class Migration(migrations.Migration):
    dependencies = [("catalog", "0014_arabic_groups")]

    operations = [migrations.RunPython(add, migrations.RunPython.noop)]
