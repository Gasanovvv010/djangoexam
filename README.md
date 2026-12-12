# SkillSwap

SkillSwap is a Django platform where users publish learning offers and book lessons with each other.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Cloudinary is used when all three Cloudinary values are set in `.env`. Local media storage is used during development when they are empty.

## Tests

```bash
python manage.py test
```
