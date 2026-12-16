// GameNight - pelny cykl zycia aplikacji:
// Checkout -> Wersja -> Lint -> Testy -> SonarQube -> Obraz Docker -> Rejestr
// -> Deploy dev -> Deploy staging -> (zatwierdzenie) -> Deploy prod
// Wdrozenia wykonuje Ansible (ansible/deploy.yml) z automatycznym rollbackiem.

def deployTo(String targetEnv) {
    def failEnv = params.SIMULATE_FAILURE == targetEnv
    def status = sh(returnStatus: true, script: """
        cd ansible
        ansible-playbook deploy.yml \
          -e target_env=${targetEnv} \
          -e image=${env.IMAGE} \
          -e app_version=${env.APP_VERSION} \
          -e simulate_failure=${failEnv}
    """)
    if (status != 0) {
        env.ROLLBACK_ENV = targetEnv
        error("Wdrozenie ${env.APP_VERSION} na ${targetEnv} nie powiodlo sie - wykonano automatyczny rollback")
    }
    env.DEPLOYED_TO = env.DEPLOYED_TO ? "${env.DEPLOYED_TO}, ${targetEnv}" : targetEnv
}

pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '20'))
    }

    parameters {
        booleanParam(name: 'RUN_SONAR', defaultValue: false,
            description: 'Analiza statyczna w SonarQube (wymaga: docker compose --profile sonar up -d)')
        booleanParam(name: 'DEPLOY_PROD', defaultValue: false,
            description: 'Po staging wdroz na prod (wymaga recznego zatwierdzenia)')
        choice(name: 'SIMULATE_FAILURE', choices: ['brak', 'dev', 'staging', 'prod'],
            description: 'Demo rollbacku: wdroz na wybrane srodowisko wersje, ktora nie przejdzie health checku')
    }

    environment {
        APP_NAME = 'gamenight'
        REGISTRY = "${env.REGISTRY ?: 'localhost:5050'}"
        PIP_CACHE_DIR = '/var/jenkins_home/.pip-cache'
    }

    stages {
        stage('Wersja') {
            steps {
                script {
                    def base = readFile('VERSION').trim()
                    env.APP_VERSION = "${base}-${env.BUILD_NUMBER}"
                    env.IMAGE = "${env.REGISTRY}/${env.APP_NAME}:${env.APP_VERSION}"
                    currentBuild.displayName = "#${env.BUILD_NUMBER} v${env.APP_VERSION}"
                }
                echo "Wersja aplikacji: ${env.APP_VERSION}, obraz: ${env.IMAGE}"
            }
        }

        stage('Lint') {
            steps {
                dir('app') {
                    sh '''
                        python3 -m venv .venv
                        . .venv/bin/activate
                        pip install --quiet -r requirements-dev.txt
                        flake8 gamenight tests
                    '''
                }
            }
        }

        stage('Testy') {
            steps {
                dir('app') {
                    sh '''
                        . .venv/bin/activate
                        pytest --junitxml=test-results.xml --cov=gamenight --cov-report=xml:coverage.xml --cov-report=term
                    '''
                }
            }
            post {
                always {
                    junit 'app/test-results.xml'
                    recordCoverage(tools: [[parser: 'COBERTURA', pattern: 'app/coverage.xml']],
                                   sourceDirectories: [[path: 'app']])
                }
            }
        }

        stage('SonarQube') {
            when { expression { params.RUN_SONAR } }
            steps {
                sh '''
                    if [ ! -s /run/sonar/token ]; then
                      echo "Brak tokenu SonarQube. Uruchom: docker compose --profile sonar up -d"
                      exit 1
                    fi
                    # Poprawka sciezek w raporcie pokrycia (wzgledem katalogu repozytorium)
                    sed -i 's#<source>.*</source>#<source>app/gamenight</source>#' app/coverage.xml
                    docker run --rm -u root --network gamenight-ci \
                      --volumes-from gamenight-jenkins -w "$WORKSPACE" \
                      sonarsource/sonar-scanner-cli \
                      -Dsonar.host.url=http://sonarqube:9000 \
                      -Dsonar.token="$(cat /run/sonar/token)" \
                      -Dsonar.projectVersion="$APP_VERSION" \
                      -Dsonar.qualitygate.wait=true
                '''
            }
        }

        stage('Obraz Docker') {
            steps {
                sh '''
                    docker build \
                      --label org.opencontainers.image.version="$APP_VERSION" \
                      -t "$IMAGE" -t "$REGISTRY/$APP_NAME:latest" app
                '''
            }
        }

        stage('Publikacja w rejestrze') {
            steps {
                sh '''
                    docker push "$IMAGE"
                    docker push "$REGISTRY/$APP_NAME:latest"
                    echo "Wersje w rejestrze:"
                    curl -s "http://registry:5000/v2/$APP_NAME/tags/list" || true
                '''
            }
        }

        stage('Deploy dev') {
            steps { script { deployTo('dev') } }
        }

        stage('Deploy staging') {
            steps { script { deployTo('staging') } }
        }

        stage('Zatwierdzenie prod') {
            when { expression { params.DEPLOY_PROD } }
            steps {
                timeout(time: 15, unit: 'MINUTES') {
                    input message: "Wdrozyc ${env.APP_VERSION} na produkcje?", ok: 'Wdrazaj na prod'
                }
            }
        }

        stage('Deploy prod') {
            when { expression { params.DEPLOY_PROD } }
            steps { script { deployTo('prod') } }
        }
    }

    post {
        success {
            mail to: "${env.MAIL_TO ?: 'zespol@gamenight.local'}",
                 charset: 'UTF-8', mimeType: 'text/html',
                 subject: "SUKCES: GameNight ${env.APP_VERSION} wdrozony (${env.DEPLOYED_TO})",
                 body: """<p>Build <b>${currentBuild.displayName}</b> zakonczyl sie sukcesem.</p>
                          <p>Wdrozono na: <b>${env.DEPLOYED_TO}</b><br>Obraz: ${env.IMAGE}</p>
                          <p>dev: <a href="http://localhost:5001">localhost:5001</a>,
                             staging: <a href="http://localhost:5002">localhost:5002</a>,
                             prod: <a href="http://localhost:5003">localhost:5003</a></p>
                          <p><a href="${env.BUILD_URL}">Szczegoly builda</a></p>"""
        }
        failure {
            script {
                def rollbackInfo = env.ROLLBACK_ENV ?
                    "<p><b>Automatyczny rollback</b> na srodowisku <b>${env.ROLLBACK_ENV}</b>: przywrocono poprzednia wersje.</p>" :
                    '<p>Blad przed wdrozeniem (lint, testy, analiza lub budowanie obrazu).</p>'
                mail to: "${env.MAIL_TO ?: 'zespol@gamenight.local'}",
                     charset: 'UTF-8', mimeType: 'text/html',
                     subject: "BLAD: GameNight ${env.APP_VERSION ?: ''}${env.ROLLBACK_ENV ? ' - rollback na ' + env.ROLLBACK_ENV : ''}",
                     body: """<p>Build <b>${currentBuild.displayName}</b> zakonczyl sie bledem.</p>
                              ${rollbackInfo}
                              <p><a href="${env.BUILD_URL}console">Log builda</a></p>"""
            }
        }
        aborted {
            mail to: "${env.MAIL_TO ?: 'zespol@gamenight.local'}",
                 charset: 'UTF-8', mimeType: 'text/html',
                 subject: "PRZERWANO: GameNight ${env.APP_VERSION ?: ''}",
                 body: "<p>Build ${currentBuild.displayName} zostal przerwany (np. brak zatwierdzenia prod).</p>"
        }
    }
}
