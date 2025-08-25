# Generated migration for deleted fields

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('chat', '0009_alter_message_options_message_content_compressed_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='conversation',
            name='deleted',
            field=models.DateTimeField(db_index=True, editable=False, null=True),
        ),
        migrations.AddField(
            model_name='conversation',
            name='deleted_by_cascade',
            field=models.BooleanField(default=False, editable=False),
        ),
        migrations.AddField(
            model_name='message',
            name='deleted',
            field=models.DateTimeField(db_index=True, editable=False, null=True),
        ),
        migrations.AddField(
            model_name='message',
            name='deleted_by_cascade',
            field=models.BooleanField(default=False, editable=False),
        ),
    ]