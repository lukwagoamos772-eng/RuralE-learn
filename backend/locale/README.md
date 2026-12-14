# Translations
The UI text is English. To add a language: `python manage.py makemessages -l sw` (Swahili example), translate `locale/sw/LC_MESSAGES/django.po`, then `python manage.py compilemessages`, and add the language to `LANGUAGES` in `config/settings/base.py`.
