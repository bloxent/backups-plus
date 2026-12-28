#!/usr/bin/env bash
# clouds.sh up|down <panel>: the pretend Google and Microsoft (pretend.py) beside a test panel, under their real names. The machines of that
# panel, and no others, get a certificate authority of the test to trust, and its programs on the nodes may reach that private network.
set -e; cd "$(dirname "$0")"; export MSYS_NO_PATHCONV=1
BENCH=${2:?which panel}; own=${BENCH#byteprint-}; name=byteprint-pretend-$own; panel=$BENCH-panel-1; base=/var/lib/$BENCH; node=${NODE_PROGRAM:-byteprint-node-$own}
docker rm -f "$name" >/dev/null 2>&1 || true
[ "$1" = up ] || exit 0
hosts="accounts.google.com oauth2.googleapis.com www.googleapis.com login.microsoftonline.com graph.microsoft.com my.microsoftpersonalcontent.com example-my.sharepoint.com"
docker run --rm -v $base/pretend:/k --entrypoint sh byteprint-bakplus-far:1 -c "cd /k; [ -f all.crt ] || { openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -days 60 -subj '/CN=Test authority of this panel' -addext basicConstraints=critical,CA:TRUE -keyout ca.key -out ca.crt
openssl req -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -subj /CN=pretend -keyout host.key -out host.csr; printf 'subjectAltName=%s' \"\$(for h in $hosts; do printf 'DNS:%s,' \$h; done | sed 's/,\$//')\" > ext
openssl x509 -req -in host.csr -CA ca.crt -CAkey ca.key -CAcreateserial -days 60 -extfile ext -out host.crt; cat /etc/ssl/certs/ca-certificates.crt ca.crt > all.crt; rm ca.key; chmod 644 *.crt host.key; }" 2>/dev/null
docker create --name "$name" --network "${BENCH}_default" $(printf -- '--network-alias %s ' $hosts) --memory 1g --cpu-shares 128 -v $base/pretend:/k:ro --user 0 --entrypoint python byteprint-bakplus-game:1 /pretend.py /k/host.crt /k/host.key >/dev/null
docker cp -q pretend.py "$name:/pretend.py"; docker start "$name" >/dev/null
docker run --rm -v $base/pretend:/k:ro alpine:3 cat /k/ca.crt | docker exec -i -u 0 "$panel" sh -c 'cat > /tmp/ca.crt; grep -qF "$(sed -n 2p /tmp/ca.crt)" /etc/ssl/certs/ca-certificates.crt || cat /tmp/ca.crt >> /etc/ssl/certs/ca-certificates.crt'
sleep 1; docker exec "$panel" curl -s -o /dev/null -w 'pretend: %{http_code}\n' https://www.googleapis.com/drive/v3/about
