
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        timeout(time: 20, unit: 'MINUTES')
    }

    environment {
        CI_DB_PASSWORD = 'HostelCareTestOnly2026'
        CI_JWT_SECRET = 'HostelCareTestJWTSecretOnly2026_123456'
        CI_WARDEN_PASSWORD = 'TestWardenPassword2026'
        CI_NETWORK = "hostelcare-ci-${BUILD_NUMBER}"
        CI_DB = "hostelcare-ci-db-${BUILD_NUMBER}"
        CI_API = "hostelcare-ci-api-${BUILD_NUMBER}"
        CI_API_IMAGE = "hostelcare-api:ci-${BUILD_NUMBER}"
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Install Python Dependencies') {
            steps {
                sh '''
                    python3 -m venv .venv-ci
                    .venv-ci/bin/pip install -r requirements-test.txt
                '''
            }
        }

        stage('Build Backend Image') {
            steps {
                sh 'docker build -t "$CI_API_IMAGE" ./server'
            }
        }

        stage('Start Test Database') {
            steps {
                sh '''
                    docker network create "$CI_NETWORK"

                    docker run -d \
                      --name "$CI_DB" \
                      --network "$CI_NETWORK" \
                      --network-alias db \
                      -e POSTGRES_DB=hcms \
                      -e POSTGRES_USER=hcms \
                      -e POSTGRES_PASSWORD="$CI_DB_PASSWORD" \
                      postgres:16-alpine

                    for i in $(seq 1 30); do
                        docker exec "$CI_DB" pg_isready -U hcms -d hcms && break
                        sleep 2
                    done

                    docker exec "$CI_DB" pg_isready -U hcms -d hcms

                    docker exec "$CI_DB" createdb -U hcms hcms_test

                    docker exec -i "$CI_DB" \
                      psql -v ON_ERROR_STOP=1 -U hcms -d hcms_test \
                      < server/db/init.sql

                    docker exec -i "$CI_DB" \
                      psql -v ON_ERROR_STOP=1 -U hcms -d hcms_test \
                      < server/db/migrations/002_complaint_votes.sql
                '''
            }
        }

        stage('Start Test API') {
            steps {
                sh '''
                    docker run -d \
                      --name "$CI_API" \
                      --network "$CI_NETWORK" \
                      -p 4011:4000 \
                      -e DATABASE_URL="postgres://hcms:${CI_DB_PASSWORD}@db:5432/hcms_test" \
                      -e JWT_SECRET="$CI_JWT_SECRET" \
                      -e WARDEN_PASSWORD="$CI_WARDEN_PASSWORD" \
                      -e PORT=4000 \
                      "$CI_API_IMAGE"

                    curl --fail --retry 30 --retry-connrefused \
                      --retry-delay 2 \
                      http://host.docker.internal:4011/api/health
                '''
            }
        }

        stage('Run Pytest') {
            steps {
                sh '''
                    TEST_API_URL=http://host.docker.internal:4011 \
                    WARDEN_PASSWORD="$CI_WARDEN_PASSWORD" \
                    .venv-ci/bin/python -m pytest -v
                '''
            }
        }

        stage('Build Frontend Image') {
            steps {
                sh 'docker build -t hostelcare-web:ci-${BUILD_NUMBER} ./client'
            }
        }
    }

    post {
        
        always {
            sh '''
                echo "===== API CONTAINER LOGS ====="
                docker logs "$CI_API" 2>&1 || true

                echo "===== API CONTAINER STATUS ====="
                docker inspect "$CI_API" --format '{{json .State}}' 2>/dev/null || true

                echo "===== DATABASE LOGS ====="
                docker logs "$CI_DB" 2>&1 || true

                echo "===== CLEANUP ====="
                docker rm -f "$CI_API" "$CI_DB" 2>/dev/null || true
                docker network rm "$CI_NETWORK" 2>/dev/null || true
            '''
  }


        success {
            echo 'HostelCare CI pipeline completed successfully!'
        }

        failure {
            echo 'HostelCare CI pipeline failed. Check the stage logs.'
        }
    }
}
