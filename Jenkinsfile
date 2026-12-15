pipeline {
    agent any
    options {
        timeout(time: 15, unit: 'MINUTES')
        timestamps()
        disableConcurrentBuilds()
    }
    stages {
        stage('checkout') {
            steps {
                checkout scm
            }
        }
        stage('config') {
            steps {
                sh 'bash scripts/check.sh config'
            }
        }
        stage('test') {
            steps {
                sh 'bash scripts/check.sh test'
            }
        }
        stage('build') {
            steps {
                sh 'bash scripts/check.sh build'
            }
        }
    }

    post {
        success {
            echo 'Pipeline finished successfully'
            cleanWs()
        }
        unstable {
            echo 'Pipeline finished with errors'
            cleanWs()
        }
        failure {
            echo 'Pipeline crashed'
        }
    }
}
