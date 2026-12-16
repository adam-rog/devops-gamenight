# Jenkins z Docker CLI, Docker Compose, Pythonem i Ansible.
# Cala konfiguracja (uzytkownik, poczta, job) jest w casc.yaml (Jenkins Configuration as Code).
FROM jenkins/jenkins:lts-jdk21

USER root

# Docker CLI + plugin compose (Jenkins steruje Dockerem hosta przez zamontowany docker.sock)
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl gnupg python3 python3-venv \
 && install -m 0755 -d /etc/apt/keyrings \
 && curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc \
 && chmod a+r /etc/apt/keyrings/docker.asc \
 && echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
      > /etc/apt/sources.list.d/docker.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends docker-ce-cli docker-compose-plugin \
 && rm -rf /var/lib/apt/lists/*

# Ansible w osobnym srodowisku Pythona + kolekcja community.docker
RUN python3 -m venv /opt/ansible \
 && /opt/ansible/bin/pip install --no-cache-dir ansible-core docker requests \
 && /opt/ansible/bin/ansible-galaxy collection install community.docker -p /usr/share/ansible/collections
ENV PATH="/opt/ansible/bin:${PATH}"

# Wtyczki Jenkinsa
COPY plugins.txt /usr/share/jenkins/ref/plugins.txt
RUN jenkins-plugin-cli --plugin-file /usr/share/jenkins/ref/plugins.txt

# Konfiguracja jako kod
COPY casc.yaml /var/jenkins_conf/casc.yaml
ENV CASC_JENKINS_CONFIG=/var/jenkins_conf/casc.yaml \
    JAVA_OPTS="-Djenkins.install.runSetupWizard=false -Dhudson.plugins.git.GitSCM.ALLOW_LOCAL_CHECKOUT=true"
