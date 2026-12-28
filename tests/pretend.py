"""A pretend Google Drive and a pretend OneDrive, for tests: the pages for signing in, tokens, and the calls rclone really makes. It answers under
the real names on 443, with a certificate only the machines of a test panel trust (clouds.sh). Nothing in the released programs knows it.
What a test wants (tokens that last a minute, a full drive, too many questions) it says on port 8080, where it can also look what lies there."""
import hashlib, json, re, secrets, ssl, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlencode, urlsplit

# Files go over these: an address signed for whoever has it, or, for organisations, one of SharePoint that wants a token of its own.
SIGNED, OWN = "my.microsoftpersonalcontent.com", "example-my.sharepoint.com"
FOLDER = "application/vnd.google-apps.folder"
CLIENTS = {"google-client": "google-secret", "other-google-client": "google-secret", "ms-client": "ms-secret"}
lock = threading.RLock()
START = {"life": 3600, "room": 1 << 40, "limit": 0, "limit_all": False, "cut": 0, "cut_down": 0, "refuse": None, "narrow": False, "no_refresh": False, "off": False, "slow_token": 0, "down": False, "slow": 0, "bad_secret": False, "hold": False, "bare": False}
want = dict(START)
codes, access, refresh, uploads, downloads = {}, {}, {}, {}, {}
items = {}  # id: {id, name, parent, data or None, owner (the client that made it), drive}
said = []  # every question, without secrets
count = {"renewed": 0, "exchanged": 0, "sharepoint": 0}
# As long as the real ones can be, with the signs Microsoft uses for personal accounts.
SIZE = {"ya29": 180, "eyJ": 1800, "refresh-google": 80, "refresh-ms": 1100}
new = lambda kind: f"{kind}{'.U.-!*$' if kind == 'refresh-ms' else '-'}{secrets.token_urlsafe(SIZE.get(kind, 24))}"


def add(name, parent, data, owner, drive):
    one = {"id": secrets.token_hex(12).upper(), "name": name, "parent": parent, "data": data, "owner": owner, "drive": drive, "time": "2026-12-26T12:00:00.000Z"}
    items[one["id"]] = one
    return one


for drive in ("gdrive", "personal1", "work1"):
    items[f"root-{drive}"] = {"id": f"root-{drive}", "name": "root", "parent": None, "data": None, "owner": None, "drive": drive, "time": "2026-12-26T12:00:00.000Z"}
apps = {}
used = lambda: sum(len(one["data"] or b"") for one in items.values())
children = lambda parent: [one for one in items.values() if one["parent"] == parent]


def tree(one):
    path = []
    while one and one["parent"]:
        path.insert(0, one["name"])
        one = items.get(one["parent"])
    return "/".join(path)


def drop(id):
    for one in children(id):
        drop(one["id"])
    items.pop(id, None)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def body(self):
        if "chunked" in self.headers.get("Transfer-Encoding", ""):
            whole = b""
            while size := int(self.rfile.readline().split(b";")[0], 16):
                whole += self.rfile.read(size)
                self.rfile.readline()
            self.rfile.readline()
            return whole
        return self.rfile.read(int(self.headers.get("Content-Length") or 0))

    def send(self, status, body=b"", headers=()):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(status)
        for name, value in dict(headers).items():
            self.send_header(name, value)
        if "Content-Type" not in dict(headers):
            self.send_header("Content-Type", "application/json; charset=UTF-8")
        if status != 204:
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD" and status != 204:
            self.wfile.write(body)
        said.append([self.command, self.headers.get("Host", ""), re.sub(r"(state|code|code_challenge)=[^&]+", r"\1=", self.path)[:300], status, self.headers.get("User-Agent", "")[:20], round(time.time())])

    def hang_up(self):
        said.append([self.command, self.headers.get("Host", ""), self.path[:300], 0])
        self.close_connection = True
        self.connection.close()

    def trips(self, body):
        """Files on their way here are slow, or the connection breaks."""
        if self.command not in ("POST", "PUT") or len(body) <= 200:
            return False
        time.sleep(want["slow"])
        want["cut"] -= (broken := want["cut"] > 0)
        return broken

    def all(self):
        host = self.headers.get("Host", "").split(":")[0]
        url = urlsplit(self.path)
        query = {name: values[0] for name, values in parse_qs(url.query, keep_blank_values=True).items()}
        body = self.body()
        if self.server.server_port == 8080:
            return self.control(url.path, body)
        if want["down"]:
            return self.hang_up()
        if host == "accounts.google.com" or (host == "login.microsoftonline.com" and url.path.endswith("/authorize")):
            return self.consent(host, url, query)
        if host == "oauth2.googleapis.com" or host == "login.microsoftonline.com":
            time.sleep(want["slow_token"])
            with lock:
                return self.token(host, url, {name: values[0] for name, values in parse_qs(body.decode()).items()})
        if host in (SIGNED, OWN):
            if self.trips(body):
                return self.hang_up()
            with lock:
                return self.piece(host, url, body)
        who = access.get(self.headers.get("Authorization", "").removeprefix("Bearer "))
        with lock:
            if want["limit"] or want["limit_all"]:
                want["limit"] = max(0, want["limit"] - 1)
                if host == "graph.microsoft.com":
                    return self.send(429, {"error": {"code": "activityLimitReached", "message": "The request has been throttled"}}, {"Retry-After": "1"})
                return self.google(403 if want["limit"] % 2 else 429, "userRateLimitExceeded" if want["limit"] % 2 else "rateLimitExceeded", "Rate Limit Exceeded")
        if who is None or who["until"] < time.time():
            return self.send(401, {"error": {"code": "InvalidAuthenticationToken", "message": "Lifetime validation failed, the token is expired."}}) if host == "graph.microsoft.com" else self.google(401, "authError", "Invalid Credentials")
        if self.trips(body):
            return self.hang_up()
        with lock:
            return self.graph(who, url, query, body) if host == "graph.microsoft.com" else self.drive(who, url, query, body)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = all

    # What a test says and asks

    def control(self, path, body):
        global want
        asked = json.loads(body or b"{}")
        with lock:
            if path == "/set":
                want.update(asked)
            elif path == "/reset":
                want = dict(START)
            elif path == "/expire":
                for one in access.values():
                    one["until"] = 0
            elif path == "/withdraw":
                refresh.clear()
                access.clear()
            elif path == "/secrets":
                return self.send(200, [*access, *refresh, *CLIENTS.values()])
            elif path == "/forget":
                said.clear()
                count.update(renewed=0, exchanged=0)
            elif path == "/drop":
                for one in [one for one in items.values() if one["parent"] and re.search(asked["path"], tree(one))]:
                    drop(one["id"])
            files = sorted([one["drive"], tree(one), None if one["data"] is None else len(one["data"])] for one in items.values() if one["parent"])
            return self.send(200, {"files": files, "said": said[-3000:], "count": count, "refresh": len(refresh)})

    # Signing in

    def consent(self, host, url, query):
        kind = "google" if host == "accounts.google.com" else "ms"
        if CLIENTS.get(query.get("client_id")) is None or not query.get("redirect_uri", "").startswith("http"):
            return self.send(400, {"error": "invalid_request"})
        back = {"state": query["state"]}
        if want["refuse"]:
            back["error"] = want["refuse"]
        else:
            back["code"] = new("code")
            tenant = url.path.split("/")[1] if kind == "ms" else None
            codes[back["code"]] = {"kind": kind, "client": query["client_id"], "redirect": query["redirect_uri"], "challenge": query.get("code_challenge"), "scope": query["scope"], "tenant": tenant, "offline": query.get("access_type") == "offline" or "offline_access" in query["scope"], "until": time.time() + 60}
        to = query["redirect_uri"] + "?" + urlencode(back)
        if want["hold"]:
            # As over there: a page that waits for somebody, in a group of windows of its own.
            return self.send(200, f"<!doctype html><title>Pretend</title><a id=yes href='{to.replace('&', '&amp;')}'>Allow</a>".encode(), {"Content-Type": "text/html", "Cross-Origin-Opener-Policy": "same-origin"})
        self.send(302, b"", {"Location": to})

    def token(self, host, url, form):
        kind = "google" if host == "oauth2.googleapis.com" else "ms"
        if want["bad_secret"] or CLIENTS.get(form.get("client_id")) != form.get("client_secret"):
            return self.send(401, {"error": "invalid_client", "error_description": "AADSTS7000215: Invalid client secret provided."})
        if form.get("grant_type") == "authorization_code":
            code = codes.pop(form.get("code"), None)
            verifier = secrets_plain(form.get("code_verifier", ""))
            if code is None or code["kind"] != kind or code["until"] < time.time() or code["redirect"] != form.get("redirect_uri") or code["challenge"] != verifier or code["client"] != form["client_id"]:
                return self.send(400, {"error": "invalid_grant"})
            about = {"kind": kind, "client": code["client"], "scope": code["scope"], "tenant": code["tenant"]}
            count["exchanged"] += 1
        else:
            about = refresh.get(form.get("refresh_token"))
            if about is None or about["kind"] != kind or about["client"] != form["client_id"] or (kind == "ms" and url.path.split("/")[1] != about["tenant"]):
                return self.send(400, {"error": "invalid_grant", "error_description": "Token has been expired or revoked."})
            if form.get("scope", "").startswith("https://"):
                count["sharepoint"] += 1
                token = new("eyJ")
                access[token] = {**about, "for": form["scope"], "until": time.time() + want["life"]}
                return self.send(200, {"access_token": token, "token_type": "Bearer", "expires_in": want["life"], "scope": form["scope"]})
            count["renewed"] += 1
        token = new("ya29" if kind == "google" else "eyJ")
        access[token] = {**about, "until": time.time() + want["life"]}
        answer = {"access_token": token, "token_type": "Bearer", "expires_in": want["life"], "scope": "openid" if want["narrow"] else about["scope"]}
        # Google gives one with the sign-in only; Microsoft a new one every time, and the old one stays good.
        if not want["no_refresh"] and (kind == "ms" or form["grant_type"] == "authorization_code"):
            answer["refresh_token"] = new(f"refresh-{kind}")
            refresh[answer["refresh_token"]] = about
        self.send(200, answer)

    # Google Drive

    def google(self, status, reason, message):
        self.send(status, {"error": {"code": status, "message": message, "errors": [{"domain": "global", "reason": reason, "message": message}]}})

    def as_google(self, one):
        about = {"id": one["id"], "name": one["name"], "mimeType": FOLDER if one["data"] is None else "application/octet-stream", "parents": [one["parent"]], "trashed": False, "createdTime": one["time"], "modifiedTime": one["time"]}
        if one["data"] is not None:
            about |= {"size": str(len(one["data"])), "md5Checksum": hashlib.md5(one["data"]).hexdigest(), "sha1Checksum": hashlib.sha1(one["data"]).hexdigest(), "sha256Checksum": hashlib.sha256(one["data"]).hexdigest()}
        return about

    def drive(self, who, url, query, body):
        if want["off"]:
            return self.google(403, "accessNotConfigured", "Google Drive API has not been used in project 1 before or it is disabled.")
        if who["kind"] != "google" or "drive.file" not in who["scope"]:
            return self.google(403, "insufficientPermissions", "Request had insufficient authentication scopes.")
        path = url.path.replace("/upload", "", 1)
        # drive.file: what somebody else made is not there for this client.
        mine = lambda id: (one := items.get(id)) and one["owner"] == who["client"] and one
        if path == "/drive/v3/about":
            return self.send(200, {"user": {"emailAddress": "owner@example.test", "displayName": "Owner", "permissionId": "0815"}, "storageQuota": {"limit": str(want["room"]), "usage": str(used())}})
        if path == "/drive/v3/files" and self.command == "GET":
            q = query.get("q", "")
            found = [one for one in items.values() if one["drive"] == "gdrive" and one["owner"] == who["client"]]
            if parents := re.findall(r"'([^']+)' in parents", q):
                parents = ["root-gdrive" if parent == "root" else parent for parent in parents]
                found = [one for one in found if one["parent"] in parents]
            if names := re.findall(r"name='((?:[^'\\]|\\.)*)'", q):
                names = [re.sub(r"\\(.)", r"\1", name) for name in names]
                found = [one for one in found if one["name"] in names]
            if f"mimeType='{FOLDER}'" in q:
                found = [one for one in found if one["data"] is None]
            elif f"mimeType!='{FOLDER}'" in q:
                found = [one for one in found if one["data"] is not None]
            return self.send(200, {"files": [self.as_google(one) for one in found], "incompleteSearch": False})
        if url.path.startswith("/upload/") and query.get("upload_id"):
            return self.resumed(uploads[query["upload_id"]], body, 308, lambda one: self.as_google(one))
        if path == "/drive/v3/files" or (path.startswith("/drive/v3/files/") and self.command == "PATCH"):
            old = None if path == "/drive/v3/files" else mine(path.split("/")[4])
            if old is False or (old is None and self.command == "PATCH"):
                return self.google(404, "notFound", "File not found.")
            data, about = b"", body
            if query.get("uploadType") == "multipart":
                edge = re.search(r'boundary="?([^";]+)', self.headers["Content-Type"])[1].encode()
                _, first, second = body.split(b"--" + edge, 2)
                about = first.split(b"\r\n\r\n", 1)[1]
                data = second.split(b"\r\n\r\n", 1)[1].rsplit(b"\r\n--" + edge, 1)[0]
            about = json.loads(about or b"{}")
            parent = (about.get("parents") or ["root"])[0]
            parent = "root-gdrive" if parent == "root" else parent
            if url.path.startswith("/upload/"):
                size = len(data) if query["uploadType"] == "multipart" else int(self.headers.get("X-Upload-Content-Length") or 0)
                if used() + size > want["room"]:
                    return self.google(403, "storageQuotaExceeded", "The user's Drive storage quota has been exceeded.")
            if query.get("uploadType") == "resumable":
                id = new("up")
                uploads[id] = {"data": b"", "end": lambda data: add(about["name"], parent, data, who["client"], "gdrive") if old is None else old.update(data=data) or old}
                return self.send(200, b"", {"Location": f"https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable&upload_id={id}"})
            if old is None:
                old = add(about["name"], parent, None if about.get("mimeType") == FOLDER else data, who["client"], "gdrive")
            elif query.get("uploadType"):
                old["data"] = data
            return self.send(200, self.as_google(old))
        one = mine(path.split("/")[4]) if path.startswith("/drive/v3/files/") else None
        if not one:
            return self.google(404, "notFound", f"File not found: {path.split('/')[-1]}.")
        if self.command == "DELETE":
            drop(one["id"])
            return self.send(204)
        return self.content(one) if query.get("alt") == "media" else self.send(200, self.as_google(one))

    def content(self, one):
        data = one["data"]
        found = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if want["cut_down"] and len(data) > 200:
            want["cut_down"] -= 1
            return self.hang_up()
        if not found:
            return self.send(200, data, {"Content-Type": "application/octet-stream"})
        first, last = (int(found[1]), int(found[2]) if found[2] else len(data) - 1) if found[1] else (max(0, len(data) - int(found[2])), len(data) - 1)
        last = min(last, len(data) - 1)
        self.send(206, data[first : last + 1], {"Content-Type": "application/octet-stream", "Content-Range": f"bytes {first}-{last}/{len(data)}"})

    def resumed(self, upload, body, more, show):
        place = re.match(r"bytes (\d+)-(\d+)/(\d+|\*)", self.headers.get("Content-Range", ""))
        if place:
            upload["data"] = upload["data"][: int(place[1])] + body
            if place[3] == "*" or len(upload["data"]) < int(place[3]):
                return self.send(more, {"nextExpectedRanges": [f"{len(upload['data'])}-"]}, {"Range": f"bytes=0-{len(upload['data']) - 1}"})
        self.send(200, show(upload["end"](upload["data"])))

    # OneDrive

    def as_graph(self, one):
        about = {"id": one["id"], "name": one["name"], "size": len(one["data"] or b""), "createdDateTime": one["time"], "lastModifiedDateTime": one["time"], "createdBy": {"user": {"displayName": "Owner", "email": "owner@example.test"}}, "fileSystemInfo": {"createdDateTime": one["time"], "lastModifiedDateTime": one["time"]},
                 "parentReference": {"driveId": one["drive"], "driveType": "personal" if one["drive"] == "personal1" else "business", "id": one["parent"], "path": f"/drives/{one['drive']}/root:"}}
        return about | ({"folder": {"childCount": len(children(one["id"]))}} if one["data"] is None else {"file": {"mimeType": "application/octet-stream", "hashes": {}}})

    def no(self, status, code):
        self.send(status, {"error": {"code": code, "message": code, "innerError": {}}})

    def piece(self, host, url, body):
        sent = self.headers.get("Authorization", "").removeprefix("Bearer ")
        # A token of Graph has no business here, and an address that is signed refuses one.
        if (host == SIGNED or "tempauth" in url.query) == bool(sent) or (sent and (access.get(sent, {}).get("for") != f"https://{OWN}/.default" or access[sent]["until"] < time.time())):
            return self.send(401, {"error": {"code": "unauthenticated", "message": "The request is not authenticated."}})
        if one := items.get(downloads.get(url.path[1:])):
            return self.content(one)
        upload = uploads.get(url.path[1:])
        if upload is None:
            return self.no(404, "itemNotFound")
        if self.command == "DELETE":
            uploads.pop(url.path[1:])
            return self.send(204)
        if self.command == "GET":
            return self.send(200, {"expirationDateTime": "2030-01-01T00:00:00Z", "nextExpectedRanges": [f"{len(upload['data'])}-"]})
        if used() + len(upload["data"]) + len(body) > want["room"]:
            return self.full()
        self.resumed(upload, body, 202, self.as_graph)

    def full(self):
        self.send(507, {"error": {"code": "quotaLimitReached", "message": "Insufficient Space Available", "innerError": {"code": "quotaLimitReached"}}})

    def graph(self, who, url, query, body):
        small = "Files.ReadWrite.AppFolder" in who["scope"]
        if who["kind"] != "ms" or "Files.ReadWrite" not in who["scope"]:
            return self.no(403, "accessDenied")
        drive = "personal1" if who["tenant"] == "consumers" else "work1"
        path = unquote(url.path).removeprefix("/v1.0")
        if path == "/me/drive/special/approot":
            if who["client"] not in apps or apps[who["client"]] not in items:
                top = next((one for one in children(f"root-{drive}") if one["name"] == "Apps"), None) or add("Apps", f"root-{drive}", None, None, drive)
                apps[who["client"]] = add("Backups of the panel", top["id"], None, None, drive)["id"]
            folder = self.as_graph(items[apps[who["client"]]])
            if want["bare"]:
                folder = {**{name: about for name, about in folder.items() if name != "parentReference"}, "id": f"{drive}!s{folder['id']}"}
            return self.send(200, folder)
        if path == "/me/drive":
            return self.no(403, "accessDenied") if small else self.send(200, {"id": drive, "driveType": "business", "owner": {"user": {"displayName": "Owner", "email": "owner@example.test"}}})
        found = re.match(r"/drives/([^/]+)/(?:items/([^/:]+)|root)(?::/([^:]*)(?::|$))?(/.*)?$", path)
        if not found or found[1].lower() != drive:
            return self.no(404, "itemNotFound")
        # The right to the folder of the app opens nothing by a path from the top of the drive.
        if small and not found[2]:
            return self.no(403, "accessDenied")
        one, rest = items.get(found[2] or f"root-{drive}"), found[4] or ""
        if one is None:
            return self.no(404, "itemNotFound")
        if small and not (tree(one) + "/").startswith("Apps/Backups of the panel/"):
            return self.no(403, "accessDenied")
        names = [name for name in (found[3] or "").split("/") if name]
        for at, name in enumerate(names):
            below = next((child for child in children(one["id"]) if child["name"].lower() == name.lower()), None)
            if below is None:
                return self.write(one, name, rest, body, drive) if at == len(names) - 1 and rest in ("/content", "/createUploadSession") else self.no(404, "itemNotFound")
            one = below
        if rest == "/children" and self.command == "GET":
            return self.send(200, {"value": [self.as_graph(child) for child in children(one["id"])]})
        if rest == "/children":
            asked = json.loads(body)
            if any(child["name"].lower() == asked["name"].lower() for child in children(one["id"])):
                return self.no(409, "nameAlreadyExists")
            return self.send(201, self.as_graph(add(asked["name"], one["id"], None, who["client"], drive)))
        if rest == "/content" and self.command == "GET":
            id = new("down")
            downloads[id] = one["id"]
            return self.send(302, b"", {"Location": f"https://{OWN if one['drive'] == 'work1' else SIGNED}/{id}?tempauth=v1.signed"})
        if rest in ("/content", "/createUploadSession"):
            return self.write(items[one["parent"]], one["name"], rest, body, drive, one)
        if self.command == "DELETE" or rest == "/permanentDelete":
            drop(one["id"])
            return self.send(204)
        self.send(200, self.as_graph(one))

    def write(self, folder, name, rest, body, drive, old=None):
        size = len(body) if rest == "/content" else 0
        if used() + size > want["room"]:
            return self.full()
        end = lambda data: add(name, folder["id"], data, None, drive) if old is None else old.update(data=data) or old
        if rest == "/content":
            return self.send(201, self.as_graph(end(body)))
        id = new("up")
        uploads[id] = {"data": b"", "end": end}
        self.send(200, {"uploadUrl": f"https://{OWN if drive == 'work1' else SIGNED}/{id}", "expirationDateTime": "2030-01-01T00:00:00Z"})


def secrets_plain(verifier):
    import base64

    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()


control = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
threading.Thread(target=control.serve_forever, daemon=True).start()
context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.load_cert_chain(sys.argv[1], sys.argv[2])


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 100

    def get_request(self):
        plain, address = self.socket.accept()
        plain.settimeout(90)
        return context.wrap_socket(plain, server_side=True, do_handshake_on_connect=False), address

    def handle_error(self, *_):
        pass


Server(("0.0.0.0", 443), Handler).serve_forever()
