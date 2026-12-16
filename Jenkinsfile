
pipeline {
    agent any

    stages {
        stage('Checkout') {
            steps {
                echo 'Checking out SmartBus project'
                checkout scm
            }
        }

        stage('Python Version') {
            steps {
                bat 'python --version'
            }
        }

        stage('Install Dependencies') {
            steps {
                bat 'python -m pip install -r requirements.txt'
            }
        }

        stage('Run Tests') {
            steps {
                bat 'python -m pytest -v'
            }
        }
    }

    post {
        success {
            echo 'SmartBus CI Pipeline Successful!'
        }
        failure {
            echo 'SmartBus CI Pipeline Failed!'
        }
    }
}
