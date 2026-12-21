# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
# The app "Vedetta cards": the integration of the two dashboard cards and the one module that copies it (stdlib only, no pip, no venv).
# The context of the build is vedetta/ (the integration has a single source, vedetta/integration/vedetta): from the root of the repo,
#   docker build -f vedetta_cards/Dockerfile vedetta
# The base image is the one of vedetta/Dockerfile, pinned the same way (tag and digest); tests/check_integration_install.py keeps them equal.
FROM ghcr.io/home-assistant/base:3.24-2026.11.1@sha256:5021aac8a4b7f2a1397e23a9749dfe9f736463ffa471df6b200216c68d530fe6

RUN apk add --no-cache python3

WORKDIR /app
COPY VERSION /app/VERSION
COPY LICENSE NOTICE /app/
# Kept at app/ha/ so the module finds the integration where the main image has it (/app/integration/vedetta).
COPY app/ha/integration_install.py /app/app/ha/integration_install.py
COPY integration/vedetta /app/integration/vedetta

# Runs once and exits: the message in the log says what was done (isolated mode: nothing is imported from the environment).
CMD ["python3", "-I", "/app/app/ha/integration_install.py"]
