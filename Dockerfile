FROM eclipse-temurin:25-jdk-noble
ARG GHIDRA_VERSION=12.2
ARG GHIDRA_RELEASE_DATE=20261016
ARG GHIDRA_SHA256=2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-venv curl ca-certificates unzip xvfb x11vnc novnc websockify \
    fluxbox mousepad dbus-x11 x11-utils fonts-dejavu-core libxrender1 libxtst6 \
    libxi6 libfreetype6 libxext6 libx11-6 libgl1 libnss3 libasound2t64 \
    && rm -rf /var/lib/apt/lists/*
RUN curl --fail --location --retry 3 \
    "https://github.com/NationalSecurityAgency/ghidra/releases/download/Ghidra_${GHIDRA_VERSION}_build/ghidra_${GHIDRA_VERSION}_PUBLIC_${GHIDRA_RELEASE_DATE}.zip" \
    -o /tmp/ghidra.zip \
    && echo "${GHIDRA_SHA256}  /tmp/ghidra.zip" | sha256sum -c - \
    && unzip -q /tmp/ghidra.zip -d /opt \
    && mv "/opt/ghidra_${GHIDRA_VERSION}_PUBLIC" /opt/ghidra \
    && rm /tmp/ghidra.zip \
    && python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-index -f /opt/ghidra/Ghidra/Features/PyGhidra/pypkg/dist pyghidra
RUN useradd --create-home --shell /bin/bash analyst \
    && mkdir -p /home/analyst/ghidra_scripts/reallm_toolkit /home/analyst/reallm_logs /home/analyst/project /challenge \
    && chown -R analyst:analyst /home/analyst
COPY reallm_toolkit/*.py /home/analyst/ghidra_scripts/reallm_toolkit/
# The benchmark and coordinator tools must not be available during participant sessions.
RUN cd /home/analyst/ghidra_scripts/reallm_toolkit && rm -f RunAnnotationExperiment.py BatchEvaluation.py EvaluationDataset.py
# Runnable toolkit scripts belong in Ghidra's default enabled user directory.
# Imports still use the toolkit subdirectory, where its helper modules remain.
RUN for script in /home/analyst/ghidra_scripts/reallm_toolkit/*.py; do \
        if grep -q '^#@category REaLLM Local' "$script"; then \
            mv "$script" /home/analyst/ghidra_scripts/; \
        fi; \
    done
COPY docker/launch_experiment.py /usr/local/bin/reallm-launch.py
COPY docker/reallm_toolbar.py /usr/local/bin/reallm_toolbar.py
COPY docker/entrypoint.sh /usr/local/bin/reallm-entrypoint
RUN chmod 755 /usr/local/bin/reallm-entrypoint
ENV HOME=/home/analyst PATH=/opt/venv/bin:$PATH DISPLAY=:1 GHIDRA_INSTALL_DIR=/opt/ghidra
USER analyst
WORKDIR /home/analyst
EXPOSE 6080
HEALTHCHECK --interval=15s --timeout=5s --start-period=90s CMD python -c "import urllib.request,socket; urllib.request.urlopen('http://127.0.0.1:6080/vnc.html',timeout=3).close(); socket.create_connection(('127.0.0.1',5900),3).close()"
ENTRYPOINT ["/usr/local/bin/reallm-entrypoint"]
