from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("catalog", "0006_seed_lessons")]

    operations = [
        migrations.AddField(
            model_name="lesson",
            name="kind",
            field=models.CharField(
                choices=[("phrases", "Frases"), ("vocabulary", "Vocabulário"), ("grammar", "Gramática")],
                default="phrases",
                max_length=10,
                verbose_name="tipo",
            ),
        ),
        migrations.AddField(
            model_name="lesson",
            name="body_pt",
            field=models.TextField(blank=True, help_text="Gramática: a regra.", verbose_name="explicação"),
        ),
    ]
