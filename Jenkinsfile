def runRemoteSsh(String remoteCmd) {
    withCredentials([
        usernamePassword(
            credentialsId: 'ssh-grupo3-credentials',
            usernameVariable: 'SSH_USER',
            passwordVariable: 'SSH_PASS'
        )
    ]) {
        withEnv([
            "REMOTE_CMD=${remoteCmd}",
            "TARGET_HOST=${params.DEPLOY_HOST ?: '158.170.12.103'}"
        ]) {
            sh '''
                set -e
                ASKPASS_SCRIPT=$(mktemp)
                trap 'rm -f "$ASKPASS_SCRIPT"' EXIT
                echo '#!/bin/sh' > "$ASKPASS_SCRIPT"
                echo 'echo "$SSH_PASS"' >> "$ASKPASS_SCRIPT"
                chmod 700 "$ASKPASS_SCRIPT"

                export SSH_ASKPASS="$ASKPASS_SCRIPT"
                export SSH_ASKPASS_REQUIRE=force
                export DISPLAY=:0

                ssh -o StrictHostKeyChecking=accept-new \
                    -o PreferredAuthentications=password,keyboard-interactive \
                    -o PubkeyAuthentication=no \
                    -o ConnectTimeout=15 \
                    "${SSH_USER}@${TARGET_HOST}" "$REMOTE_CMD"
            '''
        }
    }
}

pipeline {
    agent any

    parameters {
        string(name: 'DEPLOY_HOST', defaultValue: '158.170.12.103', description: 'IP o hostname del servidor productivo')
        string(name: 'GIT_BRANCH', defaultValue: 'main', description: 'Rama Git a desplegar en ~/vulnapp')
    }

    triggers {
        pollSCM('H/5 * * * *')
    }

    options {
        timestamps()
        disableConcurrentBuilds()
        timeout(time: 10, unit: 'MINUTES')
    }

    stages {
        stage('1. Sync Repository on Server') {
            steps {
                script {
                    echo "=== Sincronizando ~/vulnapp (${params.GIT_BRANCH}) en ${params.DEPLOY_HOST} ==="
                    runRemoteSsh('''
                        set -e
                        git -C ~/vulnapp fetch origin
                        git -C ~/vulnapp checkout main
                        git -C ~/vulnapp reset --hard origin/main
                        git -C ~/vulnapp log -1 --oneline
                    ''')
                }
            }
        }

        stage('2. Pre-Deploy Config & TLS Checks') {
            steps {
                script {
                    echo "=== Verificando .env y certificados TLS en ~/vulnapp ==="
                    runRemoteSsh('''
                        set -e
                        cd ~/vulnapp
                        test -f .env || { echo "ERROR: Falta .env en ~/vulnapp"; exit 1; }
                        test -f ./nginx/ssl/nginx-selfsigned.crt || { echo "ERROR: Falta certificado TLS de Nginx"; exit 1; }
                        test -f ./nginx/ssl/nginx-selfsigned.key || { echo "ERROR: Falta llave privada TLS de Nginx"; exit 1; }
                        test -f ~/certs_db/nginx-selfsigned.crt || { echo "ERROR: Falta certificado TLS de TimescaleDB"; exit 1; }
                        echo "Archivos de configuración y certificados TLS verificados."
                    ''')
                }
            }
        }

        stage('3. Rebuild & Deploy Containers (Podman)') {
            steps {
                script {
                    echo "=== Reconstruyendo imágenes y levantando stack productivo ==="
                    runRemoteSsh('''
                        set -e
                        cd ~/vulnapp
                        (podman-compose down || podman compose down || true)
                        (podman-compose up -d --build || podman compose up -d --build)
                    ''')
                }
            }
        }

        stage('4. Post-Deploy Health Check') {
            steps {
                script {
                    echo "=== Verificando contenedores y respuesta HTTPS ==="
                    runRemoteSsh('''
                        set -e
                        sleep 5
                        podman ps --format "table {{.Names}}\\t{{.Status}}\\t{{.Ports}}"

                        for i in $(seq 1 20); do
                            if curl -skf https://localhost:8103/ > /dev/null; then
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
                    ''')
                }
            }
        }
    }

    post {
        success {
            echo "Despliegue productivo completado con éxito en https://158.170.12.103/grupo3/"
        }
        failure {
            echo "Falló el despliegue productivo en ${params.DEPLOY_HOST}. Revisar Console Output."
        }
    }
}
