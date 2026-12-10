import django.core.validators
import movie_storage.media_files
import movie_storage.storage
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('movie_storage', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='video',
            name='processing_revision',
            field=models.UUIDField(editable=False, null=True),
        ),
        migrations.AddField(
            model_name='video',
            name='state',
            field=models.CharField(choices=[('pending', 'Pending'), ('processing', 'Processing'), ('ready', 'Ready'), ('failed', 'Failed')], default='pending', editable=False, max_length=10),
        ),
        migrations.AlterField(
            model_name='video',
            name='source_file',
            field=models.FileField(storage=movie_storage.storage.get_private_video_storage, upload_to=movie_storage.media_files.original_upload_path, validators=[django.core.validators.FileExtensionValidator(['mp4', 'mov', 'mkv', 'webm'])]),
        ),
    ]
