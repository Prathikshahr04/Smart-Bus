
pipeline {
    agent any

    environment {
        PYTHON = 'C:\\Users\\pruth\\AppData\\Local\\Programs\\Python\\Python39\\python.exe'
    }

    stages {
        stage('Checkout') {
            steps {
                echo 'Checking out SmartBus project'
                checkout scm
            }
        }

        stage('Python Version') {
            steps {
                bat '"%PYTHON%" --version'
            }
        }

        stage('Install Dependencies') {
            steps {
                bat '"%PYTHON%" -m venv .venv'
                bat '.venv\\Scripts\\python.exe -m pip install --upgrade pip'
                bat '.venv\\Scripts\\python.exe -m pip install -r requirements.txt'
            }
        }

        stage('Run Tests') {
            steps {
                bat '.venv\\Scripts\\python.exe -m pytest -v'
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
