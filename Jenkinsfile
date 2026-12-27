pipeline {
  agent any
  stages {
    stage('Test') {
      steps { sh 'docker build --target test -t newacweb:test .' }
    }
    stage('Build') {
      steps { sh 'docker build -t newacweb:latest .' }
    }
    stage('Deploy') {
      when { branch 'main' }
      steps {
        sh 'docker rm -f newacweb || true'
        sh 'docker run -d --name newacweb -p 8000:8000 newacweb:latest'
      }
    }
  }
}