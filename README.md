# 🎮 GameNight: CI/CD z Jenkinsem, Dockerem i Ansible

Projekt zaliczeniowy z przedmiotu **DevOps i mikrousługi**.
Zespół: Aleksandra Pstrong, Maciej Zarzycki, Adam Róg.

**GameNight** to mała aplikacja webowa (Python, Flask, PostgreSQL), w której ekipa dodaje gry i głosuje, w co gra w piątek.
Najważniejsza część projektu to **automatyczny proces dostarczania**: od commita w GitHubie,
przez testy i analizę kodu, po wdrożenie na trzy środowiska z automatycznym rollbackiem i powiadomieniem email.

Całość uruchamia się jednym poleceniem na dowolnym komputerze z Dockerem (Windows, macOS, Linux).

---

## Szybki start

Wymagania: [Docker Desktop](https://www.docker.com/products/docker-desktop/) (lub Docker Engine z Compose) i Git.

```bash
git clone https://github.com/adam-rog/devops-gamenight.git
cd devops-gamenight
docker compose up -d --build
```

Pierwszy start trwa kilka minut (budowanie obrazu Jenkinsa z wtyczkami). Potem:

| Usługa | Adres | Login |
|---|---|---|
| Jenkins | http://localhost:8081 | `admin` / `admin` |
| Mailpit (skrzynka z mailami pipeline'u) | http://localhost:8025 | – |
| Rejestr obrazów Docker | http://localhost:5050/v2/_catalog | – |
| GameNight **dev** (po buildzie) | http://localhost:5001 | – |
| GameNight **staging** (po buildzie) | http://localhost:5002 | – |
| GameNight **prod** (po zatwierdzeniu) | http://localhost:5003 | – |

W Jenkinsie jest już gotowy job **GameNight**. Kliknij go, potem **Build Now**
(pierwszy build), a kolejne przez **Build with Parameters**.

Opcjonalnie SonarQube (ok. 3 GB RAM):

```bash
docker compose --profile sonar up -d
```

SonarQube: http://localhost:9000 (`admin` / `GameNight-Admin-2026`). Potem build z parametrem `RUN_SONAR`.

Zatrzymanie: `docker compose down` (dane zostają w wolumenach). Pełne czyszczenie: `docker compose down -v`.

> Fork lub inne repo? Ustaw adres przed startem: `GIT_REPO_URL=https://github.com/<ty>/<repo>.git docker compose up -d --build`
> (w PowerShellu: `$env:GIT_REPO_URL="..."; docker compose up -d --build`).

---

## Architektura

```
            GitHub (kod + Jenkinsfile)
                     │  checkout
                     ▼
┌──────────────────────────── docker compose (platforma) ────────────────────────────┐
│  Jenkins (JCasC) ──► Lint ► Testy ► Sonar ► docker build ► push ──► Rejestr :5050  │
│        │                                                                           │
│        └─► ansible-playbook deploy.yml ──► docker compose (aplikacja)              │
│                                              ├─ gamenight-dev      :5001 + Postgres│
│        Mailpit :8025 ◄── maile               ├─ gamenight-staging  :5002 + Postgres│
│        SonarQube :9000 (profil sonar)        └─ gamenight-prod     :5003 + Postgres│
└────────────────────────────────────────────────────────────────────────────────────┘
```

Jenkins działa w kontenerze i steruje Dockerem hosta przez zamontowany `docker.sock`.
Każde środowisko to osobny projekt Docker Compose z własną bazą PostgreSQL.

### Struktura repozytorium

```
app/                      aplikacja Flask + testy pytest + Dockerfile
deploy/docker-compose.app.yml   aplikacja + PostgreSQL dla jednego środowiska
ansible/                  playbook wdrożenia z rollbackiem, opis środowisk (group_vars)
jenkins/                  obraz Jenkinsa: wtyczki (plugins.txt) i konfiguracja jako kod (casc.yaml)
sonar/init.sh             automatyczna konfiguracja SonarQube (hasło + token dla Jenkinsa)
Jenkinsfile               pipeline
docker-compose.yml        platforma CI/CD (Jenkins, Mailpit, rejestr, SonarQube)
VERSION                   wersja semantyczna aplikacji
```

---

## Pipeline (Jenkinsfile)

| Etap | Co robi |
|---|---|
| **Wersja** | czyta `VERSION` (semver) i dokleja numer builda, np. `1.0.0-7`; nazwa builda w Jenkinsie = wersja |
| **Lint** | `flake8`, czyli statyczna kontrola stylu i błędów Pythona |
| **Testy** | `pytest` + raport JUnit + raport pokrycia kodu (Coverage) |
| **SonarQube** | analiza statyczna i Quality Gate (parametr `RUN_SONAR`) |
| **Obraz Docker** | `docker build` z tagiem wersji i `latest` |
| **Publikacja w rejestrze** | `docker push` do lokalnego rejestru (historia wszystkich wersji) |
| **Deploy dev** | Ansible wdraża na dev i sprawdza `/health` |
| **Deploy staging** | jak wyżej, na staging |
| **Zatwierdzenie prod** | ręczna akceptacja (`input`), tylko z parametrem `DEPLOY_PROD` |
| **Deploy prod** | wdrożenie na produkcję |
| **post** | email: sukces / błąd / rollback / przerwanie |

### Parametry builda

- `RUN_SONAR`: włącza analizę SonarQube.
- `DEPLOY_PROD`: po staging pyta o zgodę i wdraża na prod.
- `SIMULATE_FAILURE`: **demo rollbacku**, wdraża na wybrane środowisko wersję, której health check zwraca błąd.

---

## Jak działa rollback

Playbook `ansible/deploy.yml`:

1. odczytuje obraz, który **teraz** działa na środowisku (to wersja zapasowa),
2. wdraża nowy obraz (`community.docker.docker_compose_v2`),
3. sprawdza `GET /health`. Endpoint testuje także połączenie z bazą, bo samo „200 OK” strony nie dowodzi, że zapis działa,
4. jeśli health check nie przejdzie w ~60 s, w bloku `rescue` **przywraca poprzedni obraz**, sprawdza jego zdrowie
   i kończy się błędem. Jenkins oznacza build jako nieudany i wysyła email „rollback na <środowisko>”.

Demo: zbuduj raz normalnie, potem **Build with Parameters → SIMULATE_FAILURE = staging**.
Na http://localhost:5002 nadal działa poprzednia wersja, a w Mailpit jest mail o rollbacku.

---

## Powiadomienia email

Domyślnie maile trafiają do **Mailpit**, czyli testowej skrzynki działającej w kontenerze (http://localhost:8025).
Dzięki temu powiadomienia działają od razu, bez podawania haseł.

Prawdziwa poczta (np. Gmail z hasłem aplikacji): ustaw przed startem `SMTP_HOST`, `SMTP_PORT`, `MAIL_TO`,
a dane logowania SMTP dodaj w Jenkinsie (*Manage Jenkins → System → E-mail Notification*).

---

## Kryteria zaliczenia

| Kryterium | Pkt | Realizacja |
|---|---|---|
| Instalacja i konfiguracja Jenkins | 1.0 | `jenkins/Dockerfile` + `jenkins/casc.yaml` (JCasC, job tworzony automatycznie) |
| Jenkinsfile w repozytorium GitHub | 1.0 | `Jenkinsfile` |
| Dockerfile i budowanie obrazów | 1.0 | `app/Dockerfile`, etap *Obraz Docker* |
| Pełny cykl życia w Jenkinsfile | 0.25 | wersja → lint → testy → analiza → build → push → dev → staging → prod |
| Docker Compose, wiele kontenerów | 0.25 | `docker-compose.yml` (platforma), `deploy/docker-compose.app.yml` (app + Postgres) |
| Automatyczny rollback | 0.25 | blok `rescue` w `ansible/deploy.yml` + health check |
| Powiadomienia email | 0.5 | sekcja `post` w Jenkinsfile + Mailpit |
| Automatyczne wersjonowanie | 0.25 | `VERSION` + numer builda, tagi obrazów w rejestrze |
| Wiele środowisk | 0.25 | dev / staging / prod (`ansible/group_vars/all.yml`) |
| IaC: Ansible | 0.5 | `ansible/deploy.yml` |
| Analiza statyczna (SonarQube) | 0.5 | etap *SonarQube* + `sonar-project.properties` + flake8 |
| Własna aplikacja | 0.25 | `app/` (GameNight) |
| Inne | bonus | testy z raportem pokrycia, rejestr artefaktów (odpowiednik Nexusa), health check z bazą, Jenkins jako kod |

---

## Rozwój w przyszłości

- **Nexus Repository** zamiast lekkiego `registry:2` (repozytoria Docker + PyPI proxy, polityki retencji). Wymaga ok. 2 GB RAM.
- Webhook GitHub → Jenkins zamiast ręcznego uruchamiania (wymaga publicznego adresu Jenkinsa, np. przez ngrok).
- Ansible wdrażający na zdalne serwery przez SSH (w `inventory.ini` wystarczy dodać hosty).
- Powiadomienia na Slack/Teams (webhook).

## Uruchomienie aplikacji bez Jenkinsa

```bash
cd app
python -m venv .venv && . .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest
flask --app wsgi run                               # http://localhost:5000 (SQLite)
```
