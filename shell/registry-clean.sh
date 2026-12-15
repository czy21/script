#!/bin/bash

REGISTRY_HOST=${REGISTRY_HOST}
REGISTRY_USER=${REGISTRY_USER}
REPOS=${REPOS}
TOKEN=${TOKEN}

for t in ${REPOS};do
    echo $t
    if [ "$REGISTRY_REGISTRY_HOST" = 'docker' ];then
        curl -L -X DELETE \
        -H "Authorization: Bearer $TOKEN" \
        -H "Accept: application/json" \
        "https://hub.docker.com/v2/namespaces/$REGISTRY_USER/repositories/$t"
    fi
    if [ "$REGISTRY_REGISTRY_HOST" = 'docker' ];then
        curl -L -X DELETE \
        -H "Authorization: Bearer $TOKEN" \
        -H "Accept: application/vnd.github+json" \
        -H "X-GitHub-Api-Version: 2026-03-10" \
        "https://api.github.com/REGISTRY_USER/packages/container/$t"
    fi
done