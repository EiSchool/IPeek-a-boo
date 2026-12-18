// IPeek-a-Boo v2.0 - Jenkins CI/CD pipeline (DEVASC final project).
//
// Triggered by every push to GitHub (webhook), with SCM polling as a backup
// for a Jenkins that GitHub cannot reach (e.g. running on a laptop).
//
//   Checkout -> Install -> Lint -> Unit tests -> Coverage gate -> Demo Haunted Map
//   post: JUnit report, archived map + coverage, result posted to Webex Teams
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
                sh '$PY -m flake8 . --exclude .ci-venv,.venv,exports,IPeek-a-boo --count --statistics'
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
        stage('Demo Haunted Map') {
            steps {
                // Replays the real saved trace to 8.8.8.8: proves the whole
                // trace -> geolocate -> physics -> dashboard chain still works.
                sh 'rm -rf exports/demo'
                sh '$PY app.py --demo --no-open --out exports/demo'
            }
        }
    }

    post {
        always {
            junit allowEmptyResults: true, testResults: 'test-reports/*.xml'
            archiveArtifacts artifacts: 'exports/demo/*.html, htmlcov/**', allowEmptyArchive: true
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
