// Peek-a-Board v3.0 - Jenkins CI/CD pipeline (DEVASC final project, topic 7).
//
// Triggered by every push to GitHub (webhook), with SCM polling as a backup
// for a Jenkins that GitHub cannot reach (e.g. running on a laptop).
//
//   Checkout -> Install -> Lint -> Unit tests -> Coverage gate -> Demo stand-up
//   post: JUnit report, archived coverage, result posted to Webex Teams
//
// Needs: a Jenkins agent with Python 3.10+ (see jenkins/Dockerfile), and two
// "Secret text" credentials for the Webex notice: webex-token, webex-room-id.

pipeline {
    agent any
    triggers {
        githubPush()
        pollSCM('H/5 * * * *')
    }
    options {
        timeout(time: 15, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '20'))
    }
    environment {
        PY = '.ci-venv/bin/python'
        PYTHONIOENCODING = 'utf-8'
    }

    stages {
        stage('Install') {
            steps {
                sh 'python3 -m venv .ci-venv'
                sh '$PY -m pip install --quiet -r requirements-dev.txt'
            }
        }
        stage('Lint') {
            steps {
                sh '$PY -m flake8 . --exclude .ci-venv,.venv,exports,IPeek-a-boo,activity5-netconf --count --statistics'
            }
        }
        stage('Unit tests') {
            steps {
                sh 'rm -rf test-reports'
                sh '$PY -m coverage run -m xmlrunner discover -s tests -t . -o test-reports'
            }
        }
        stage('Coverage gate') {
            steps {
                // setup.cfg: fail_under = 75
                sh '$PY -m coverage report'
                sh '$PY -m coverage html'
            }
        }
        stage('Demo stand-up') {
            steps {
                // Builds the stand-up reminder from the saved demo board (real Trello
                // JSON): proves the Trello -> backlog -> Webex message chain still works.
                sh 'mkdir -p exports/demo'
                sh '$PY app.py --demo --standup --no-post > exports/demo/standup.txt'
                sh '$PY app.py --demo --updates --no-post > exports/demo/updates.txt'
            }
        }
    }

    post {
        always {
            junit allowEmptyResults: true, testResults: 'test-reports/*.xml'
            archiveArtifacts artifacts: 'exports/demo/*.txt, htmlcov/**', allowEmptyArchive: true
            script {
                try {
                    withCredentials([string(credentialsId: 'webex-token', variable: 'WEBEX_TOKEN'),
                                     string(credentialsId: 'webex-room-id', variable: 'WEBEX_ROOM_ID')]) {
                        sh "\$PY ci/notify_webex.py ${currentBuild.currentResult}"
                    }
                } catch (err) {
                    echo "Webex notice skipped (add the webex-token and webex-room-id credentials): ${err}"
                }
            }
        }
        success { echo 'All checks passed - safe to merge.' }
        failure { echo 'Pipeline failed - do not merge.' }
    }
}
