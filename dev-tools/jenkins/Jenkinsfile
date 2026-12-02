// Jenkinsfile — Pipeline Declarativo de Despliegue Continuo (CD) en Producción
// Los controles DevSecOps (Secret Scanning, Unit Tests, SAST, SCA, Image Scan y DAST)
// se ejecutan previamente en GitHub Actions (.github/workflows/ci-cd.yml y zap.yml).

pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        timeout(time: 15, unit: 'MINUTES')
    }

    environment {
        APP_DIR    = "${env.HOME}/vulnapp"
        GIT_BRANCH = "main"
        APP_URL    = "https://localhost:8103/"
    }

    stages {
        stage('1. Sync Repository') {
            steps {
                sh '''
                    set -e
                    echo "=== Sincronizando código desde origin/${GIT_BRANCH} en ${APP_DIR} ==="
                    cd "${APP_DIR}"
                    git fetch origin
                    git checkout "${GIT_BRANCH}"
                    git pull --ff-only origin "${GIT_BRANCH}"
                    git log -1 --oneline
                '''
            }
        }

        stage('2. Pre-Deploy Security & Config Checks') {
            steps {
                sh '''
                    set -e
                    cd "${APP_DIR}"
                    echo "=== Verificando archivos de entorno y certificados TLS ==="
                    test -f .env || { echo "ERROR: Falta el archivo .env en ${APP_DIR}"; exit 1; }
                    test -f ./nginx/ssl/nginx-selfsigned.crt || { echo "ERROR: Falta certificado TLS de Nginx"; exit 1; }
                    test -f ./nginx/ssl/nginx-selfsigned.key || { echo "ERROR: Falta llave privada TLS de Nginx"; exit 1; }
                    test -f "${HOME}/certs_db/nginx-selfsigned.crt" || { echo "ERROR: Falta certificado TLS de TimescaleDB"; exit 1; }
                    echo "Archivos de configuración y certificados TLS verificados."
                '''
            }
        }

        stage('3. Rebuild & Deploy Containers (Podman Compose)') {
            steps {
                sh '''
                    set -e
                    cd "${APP_DIR}"
                    echo "=== Deteniendo contenedores actuales ==="
                    podman-compose down || true
                    echo "=== Construyendo imágenes y levantando stack productivo ==="
                    podman-compose up -d --build
                '''
            }
        }

        stage('4. Post-Deploy Health Check') {
            steps {
                sh '''
                    set -e
                    echo "=== Esperando inicialización de servicios ==="
                    sleep 5
                    podman ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

                    echo "=== Verificando respuesta HTTPS en ${APP_URL} ==="
                    for i in $(seq 1 20); do
                        if curl -skf "${APP_URL}" > /dev/null; then
                            echo "VulnApp desplegada y respondiendo correctamente sobre HTTPS."
                            exit 0
                        fi
                        echo "Esperando respuesta HTTPS... (${i}/20)"
                        sleep 2
                    done

                    echo "ERROR: La aplicación no respondió tras el despliegue."
                    podman logs --tail 30 api || true
                    podman logs --tail 30 frontend || true
                    exit 1
                '''
            }
        }
    }

    post {
        success {
            echo "Despliegue productivo completado con éxito en https://158.170.12.103/grupo3/"
        }
        failure {
            echo "Falló el despliegue productivo. Revisar los logs de consola de Jenkins."
        }
    }
}
