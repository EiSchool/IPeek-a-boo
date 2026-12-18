# Jenkins with Python, for the Peek-a-Board pipeline.
#
#   docker build -t peekaboard-jenkins jenkins/
#   docker run -d --name jenkins -p 8080:8080 -v jenkins_home:/var/jenkins_home peekaboard-jenkins
#
# Then open http://localhost:8080, unlock it with the password from
#   docker exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword
# and install the suggested plugins (they include Git, GitHub, Pipeline and JUnit).

FROM jenkins/jenkins:lts-jdk17

USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-venv python3-pip \
 && rm -rf /var/lib/apt/lists/*
USER jenkins
