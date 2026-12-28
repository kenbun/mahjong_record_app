# Isolated test runner. Never import the deployment settings here.
SECRET_KEY = 'in-memory-tests-only'
ROOT_URLCONF = 'mahjong_records.tests'
INSTALLED_APPS = ['django.contrib.contenttypes', 'django.contrib.staticfiles', 'mahjong_records']
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
DEFAULT_AUTO_FIELD = 'django.db.models.AutoField'
STATIC_URL = '/static/'
USE_TZ = True
TIME_ZONE = 'Asia/Tokyo'
TEMPLATES = [dict(BACKEND='django.template.backends.django.DjangoTemplates', APP_DIRS=True)]
