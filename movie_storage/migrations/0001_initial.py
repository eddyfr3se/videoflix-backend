import django.core.validators
import movie_storage.storage
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
    ]

    operations = [
        migrations.CreateModel(
            name='Video',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=255)),
                ('description', models.TextField()),
                ('category', models.CharField(max_length=100)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('source_file', models.FileField(storage=movie_storage.storage.get_private_video_storage, upload_to='originals/', validators=[django.core.validators.FileExtensionValidator(['mp4', 'mov', 'mkv', 'webm'])])),
                ('thumbnail', models.ImageField(blank=True, upload_to='thumbnail/', validators=[django.core.validators.FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp'])])),
            ],
            options={
                'ordering': ['-created_at', '-pk'],
            },
        ),
    ]
