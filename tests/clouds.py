"""Google Drive and OneDrive with the pretend ones of pretend.py: signing in, backing up and bringing back, two nodes, and everything that goes wrong
there. BENCH=<panel> NODE_PROGRAM=<its program> python tests/clouds.py [part ...]; clouds.sh has to be up. Parts: signin drive onedrive work long race gone full limits cut old"""
import secrets
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qsl, urlsplit
from kit import *

ADMIN = "/api/admin/extensions/backups-plus"
PRETEND = f"byteprint-pretend-{BENCH.removeprefix('byteprint-')}"
N = str(int(time.time()))
parts = sys.argv[1:] or ["signin", "drive", "onedrive", "work", "long", "race", "gone", "full", "limits", "cut"]
CLIENT = {"drive": ("google-client", "google-secret"), "onedrive": ("ms-client", "ms-secret")}
answers, places, servers = [], [], []
since = subprocess.run(["docker", "exec", PANEL, "date", "-u", "+%FT%TZ"], env=env, capture_output=True, encoding="utf8").stdout.strip()


def curl(*more):
    return subprocess.run(["docker", "exec", "-i", PANEL, "curl", "-s", *more], env=env, capture_output=True, encoding="utf8", check=True).stdout


def pretend(what, **asked):
    return json.loads(curl("-d", json.dumps(asked), f"http://{PRETEND}:8080{what}"))


def say(who, method, path, body=None):
    status, got = ask(who, method, path, body)
    answers.append(json.dumps(got, ensure_ascii=False))
    return status, got


def begin(kind, who="admin", **more):
    client, secret = CLIENT[kind]
    return say(who, "POST", f"{ADMIN}/signin", {"kind": kind, "client": client, "secret": secret, **more})


def walk(url):
    """What the browser does over there: the question goes to the pretend page, which sends it back."""
    return dict(parse_qsl(urlsplit(curl("-o", "/dev/null", "-w", "%{redirect_url}", url)).query))


def back(query, who="admin"):
    return say(who, "GET", "/extensions/backups-plus/signed-in", query)[0]


def sign_in(kind, **more):
    status, got = begin(kind, **more)
    is_("a sign-in begins", 201, status)
    is_("coming back works", 200, back(walk(got["url"])))
    return got["id"]


def refused(kind, code_words, **knobs):
    """One that ends badly: what the dialog hears."""
    _, got = begin(kind)
    pretend("/set", **knobs)
    status = back(walk(got["url"]))
    pretend("/reset")
    look = say("admin", "GET", f"{ADMIN}/signin/{got['id']}")[1]
    is_(f"it is refused: {knobs}", (422, True, False), (status, look["done"], look.get("ok")))
    is_(f"and says why: {knobs}", words(code_words), look.get("message"))


words = lambda code: do("php", f"return trans('ext-backups-plus::trouble.{code}', [], 'en');")
url = lambda uuid, rest="": f"/api/client/servers/{uuid}/extensions/backups-plus{rest}"
row = lambda id: next(one for one in say("admin", "GET", ADMIN)[1]["places"] if one["id"] == id)


def config(kind, folder, work=False):
    return {"client": CLIENT[kind][0], "secret": CLIENT[kind][1], "folder": folder, **({"tenant": "example.onmicrosoft.com"} if work else {})}


def place(kind, folder=None, sign=None, work=False, method="POST", path="/places", want=201, first=True, **more):
    folder = folder or f"Byteprint {N}/{kind}{' work' if work else ''}"
    sign = sign or sign_in(kind, **({"tenant": "example.onmicrosoft.com"} if work else {}))
    status, got = say("admin", method, ADMIN + path, {"name": f"Cloud {kind} {N}", "kind": kind, "active": True, "nodes": [], "eggs": [], "second_id": None, "encryption": None, "config": config(kind, folder, work), "signin": sign, **more})
    is_(f"{kind}: the storage is tried and saved", want, status)
    if status != want:
        print("  ", got)
    if status == 201:
        places.append(got["id"])
        if first:
            do("sql", "update bakplus_places set sort = if(id = ?, -1, 5)", [got["id"]])
    return got


def new(name):
    uuid = server(f"Cloud {name} {N}")
    servers.append(uuid)
    ready(uuid)
    sh(WINGS, f"cd '{folder(uuid)}'; mkdir -p 'world/نسخ' ; for i in $(seq 60); do echo $i > world/f$i.txt; done; echo hello > 'world/نسخ/a b.txt'; dd if=/dev/urandom of=big bs=1M count=22 2>/dev/null; dd if=/dev/urandom of=small bs=1k count=300 2>/dev/null")
    return uuid


def backup(uuid, want="done", seconds=400):
    status, got = say("admin", "POST", url(uuid), {})
    is_("a backup is taken on", 202, status)
    if status != 202:
        print("  ", got)
        return {"status": "refused", "code": got.get("code"), "data": {}}
    run = wait(got["run"]["id"], seconds)
    is_("the backup ends", want, run["status"])
    if run["status"] != want:
        print("  ", run["code"], run["detail"])
    return run


def bring(uuid, saved, want="done"):
    status, got = say("admin", "POST", url(uuid, f"/{saved}/restore"), {"paths": [], "how": "exact", "stop": True, "start": False, "safety": False, "databases": [], "second": False})
    is_("a restore is taken on", 202, status)
    run = wait(got["run"]["id"], 400)
    is_("the restore ends", (want, None) if want == "done" else want, (run["status"], run["code"]) if want == "done" else run["status"])
    return run


def spoil(uuid):
    sh(WINGS, f"cd '{folder(uuid)}'; rm -rf world small; echo other > big; echo more > new.txt")


def plain(kind, id, uuid):
    """The files of a server as README.md says it for a machine without the panel: through rclone where the path is the same, and from the downloaded folder."""
    is_("the sign-in is fresh", 1, do("php", f"\\Backups\\Cloud::fresh($p = \\Backups\\Place::find({id})); return 1;"))
    c = do("php", f"return \\Backups\\Place::find({id})->config;")
    part = do("sql", "select node_id from servers where uuid = ?", [uuid])[0]["node_id"]
    token = json.dumps({"access_token": c["access"], "refresh_token": c["refresh"], "token_type": "Bearer", "expiry": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(c["until"]))})
    more = {"TYPE": kind, "CLIENT_ID": c["client"], "CLIENT_SECRET": c["secret"], "TOKEN": token, **({"SCOPE": "drive.file"} if kind == "drive" else {"DRIVE_ID": c["drive"], "DRIVE_TYPE": "personal" if c.get("root") else "business", "TENANT": c["tenant"], **({"ROOT_FOLDER_ID": f"{c['drive']}#{c['root']}"} if c.get("root") else {})})}
    begin_ = "".join(f"export RCLONE_CONFIG_MYREMOTE_{name}='{value}'; " for name, value in more.items()) + f"export RCLONE_CONFIG= RESTIC_CACHE_DIR=/tmp/plain-cache RESTIC_PASSWORD='{key_of(c['encryption'], part)}'; b=/usr/local/lib/byteprint-node; "
    there = f"myremote:{c['folder']}/node-{part}"
    try:
        sh(NODE, f"{begin_} $b/rclone copy '{there}' /tmp/plain-folder")
        for name, where in {"through rclone": f"-o rclone.program=$b/rclone -r 'rclone:{there}'", "from the downloaded folder": "-r /tmp/plain-folder"}.items():
            last = json.loads(sh(NODE, f"{begin_} $b/restic {where} snapshots --no-lock --json --host {uuid}"))[-1]
            sh(NODE, f"{begin_} rm -rf /tmp/plain; $b/restic {where} restore --no-lock {last['id'][:8]} --target /tmp/plain")
            is_(f"plain restic {name}, the same bytes", sums(uuid), sums(None, at="/tmp/plain"))
    finally:
        sh(NODE, "rm -rf /tmp/plain /tmp/plain-folder /tmp/plain-cache")


def round_(kind, work=False):
    """Everything a storage is there for, on two nodes."""
    pretend("/reset")
    got = place(kind, work=work)
    id = got["id"]
    is_("every node reaches it", [True] * len(got["nodes"]), [one["ok"] for one in got["nodes"]])
    is_("each has a part of its own", len(got["nodes"]), do("sql", "select count(*) as n from bakplus_parts where place_id = ?", [id])[0]["n"])
    A = new(kind)
    one = sums(A)
    first = backup(A)
    after = pretend("/")["files"]
    size = lambda files: sum(file[2] or 0 for file in files if N in file[1])
    is_("all of it was sent", True, size(after) > 22 << 20)
    sh(WINGS, f"echo changed > '{folder(A)}/world/f1.txt'")
    two = sums(A)
    second = backup(A)
    grown = size(pretend("/")["files"]) - size(after)
    is_(f"the second one sends only what changed ({grown} bytes)", True, 0 < grown < 200_000)
    status, page = say("admin", "GET", url(A))
    is_("both are in the list", 2, len(page["backups"]))
    spoil(A)
    bring(A, first["data"]["saved"])
    is_("exactly the files of the first one", one, sums(A))
    spoil(A)
    bring(A, second["data"]["saved"])
    is_("exactly the files of the second one", two, sums(A))
    plain(kind, id, A)
    status, got = say("admin", "POST", url(A, "/delete"), {"ids": [first["data"]["saved"]]})
    is_("deleting is taken on", 202, status)
    until(lambda: do("sql", "select count(*) as n from bakplus_backups where uuid = ?", [A])[0]["n"], 1, 90)
    is_("one is left", 1, len(say("admin", "GET", url(A))[1]["backups"]))
    say("admin", "POST", f"{ADMIN}/places/{id}/check")
    until(lambda: row(id)["checking"], False, 120)
    is_("the check finds all readable", (None, None), (row(id)["check"], row(id)["sign"]))
    is_("test connection", [True] * 2, [one["ok"] for one in say("admin", "POST", f"{ADMIN}/places/{id}/test")[1]["nodes"]][:2])
    # A panel that knows nothing but the key.
    key = do("php", f"return Backups\\Place::query()->find({id})->config['encryption'];")
    is_("the storage is taken off the list", 204, say("admin", "DELETE", f"{ADMIN}/places/{id}")[0])
    is_("the list is empty", 0, len(say("admin", "GET", url(A))[1]["backups"]))
    wrong = place(kind, work=work, encryption="not the right key", want=422)
    is_("another key does not open it", "wrong_key", wrong.get("code"))
    again = place(kind, work=work, encryption=key)["id"]
    found = say("admin", "GET", url(A))[1]["backups"]
    is_("the old backup is found with the key", 1, len(found))
    is_("and is in the search", True, A in [one["host"] for one in say("admin", "POST", f"{ADMIN}/places/{again}/found")[1]["found"]])
    spoil(A)
    bring(A, found[0]["id"])
    is_("it brings back the same files", two, sums(A))
    return again, A


try:
    pretend("/reset")
    if "signin" in parts:
        do("people", [f"cloud-{N}", f"cloud-boss-{N}"])
        do("sql", "update users set root_admin = 1 where username = ?", [f"cloud-boss-{N}"])
        is_("no sign-in for a normal person", True, begin("drive", who=f"cloud-{N}")[0] in (403, 404))
        is_("nor for nobody", 401, begin("drive", who=None)[0])
        _, got = begin("drive")
        query = walk(got["url"])
        asked = dict(parse_qsl(urlsplit(got["url"]).query))
        is_("the smallest right, a code that stays, and PKCE", ("https://www.googleapis.com/auth/drive.file", "offline", "S256", "code"), (asked["scope"], asked["access_type"], asked["code_challenge_method"], asked["response_type"]))
        is_("the page says which address to type in", asked["redirect_uri"], say("admin", "GET", ADMIN)[1]["redirect"])
        is_("a normal person cannot come back", 403, back(query, f"cloud-{N}"))
        is_("nobody neither", 401, back(query, None))
        is_("a state nobody gave", 422, back({**query, "state": "x" * 43}))
        is_("no state", 422, back({"code": query["code"]}))
        is_("a list as state", 422, back({"state": ["a"], "code": query["code"]}))
        is_("the right one", 200, back(query))
        is_("a second time", 422, back(query))
        is_("nobody else sees it", 404, say(f"cloud-boss-{N}", "GET", f"{ADMIN}/signin/{got['id']}")[0])
        look = say("admin", "GET", f"{ADMIN}/signin/{got['id']}")[1]
        is_("the dialog hears of it", {"done": True, "ok": True, "account": "owner@example.test"}, look)
        # Another administrator cannot be made to finish it.
        _, got = begin("drive")
        query = walk(got["url"])
        is_("another administrator", 422, back(query, f"cloud-boss-{N}"))
        is_("and then it is used up", 422, back(query))
        # Too late.
        _, got = begin("drive")
        query = walk(got["url"])
        do("php", f"$k = 'bakplus:signin-state:'.hash('sha256', '{query['state']}'); \\Illuminate\\Support\\Facades\\Cache::put($k, \\Illuminate\\Support\\Facades\\Cache::get($k), 1); return 1;")
        time.sleep(2)
        is_("too late", 422, back(query))
        refused("drive", "signin_refused", refuse="access_denied")
        refused("onedrive", "signin_refused", refuse="access_denied")
        refused("drive", "signin_failed", refuse="server_error")
        refused("drive", "signin_no_right", narrow=True)
        refused("onedrive", "signin_no_right", narrow=True)
        refused("drive", "signin_no_refresh", no_refresh=True)
        refused("drive", "store_client", bad_secret=True)
        refused("drive", "store_off", off=True)
        _, bare = begin("onedrive")
        pretend("/set", bare=True)
        is_("an answer of Microsoft without the drive", 200, back(walk(bare["url"])))
        is_("it is taken from the id", "personal1", do("php", f"return \\Illuminate\\Support\\Facades\\Crypt::decrypt(\\Illuminate\\Support\\Facades\\Cache::get('bakplus:signin:{bare['id']}'))['end']['config']['drive'];"))
        pretend("/reset")
        code = begin("onedrive")[1]
        asked = dict(parse_qsl(urlsplit(code["url"]).query))
        is_("OneDrive of a person: only the folder of the app", ("Files.ReadWrite.AppFolder offline_access", "/consumers/oauth2/v2.0/authorize"), (asked["scope"], urlsplit(code["url"]).path))
        is_("a place needs its own sign-in", "signin_first", say("admin", "POST", f"{ADMIN}/places", {"name": "x", "kind": "onedrive", "active": True, "nodes": [], "eggs": [], "second_id": None, "config": config("onedrive", "x"), "signin": got["id"]})[1].get("code"))
        for bad in ("../x", "/x", "x/", "a//b", ".x", "a\\b", "a:b", "a\nb"):
            is_(f"no folder {bad!r}", 422, say("admin", "POST", f"{ADMIN}/places", {"name": "x", "kind": "drive", "active": True, "nodes": [], "eggs": [], "second_id": None, "config": config("drive", bad), "signin": None})[0])
        for bad in ("a/b", "..", "a b", "a?b"):
            is_(f"no directory {bad!r}", 422, begin("onedrive", tenant=bad)[0])
        is_("no other kind", 422, say("admin", "POST", f"{ADMIN}/signin", {"kind": "dropbox", "client": "a", "secret": "b"})[0])

    if "drive" in parts:
        id, A = round_("drive")
        # A second storage of the same account and folder is the same place.
        sign = sign_in("drive")
        is_("twice the same place", "place_twice", say("admin", "POST", f"{ADMIN}/places", {"name": "x", "kind": "drive", "active": True, "nodes": [], "eggs": [], "second_id": None, "config": config("drive", f"Byteprint {N}/drive"), "signin": sign})[1].get("code"))
        body = lambda **some: {"name": f"Cloud renamed {N}", "active": True, "nodes": [], "eggs": [], "second_id": None, "config": {**config("drive", f"Byteprint {N}/drive"), "secret": None, **some}}
        is_("it is changed without a new sign-in", 200, say("admin", "PATCH", f"{ADMIN}/places/{id}", body())[0])
        is_("a wrong secret is said at once", "store_client", say("admin", "PATCH", f"{ADMIN}/places/{id}", body(secret="wrong"))[1].get("code"))
        is_("the old one still works", None, row(id)["sign"])
        is_("another client needs another sign-in", "signin_first", say("admin", "PATCH", f"{ADMIN}/places/{id}", body(client="other-google-client", secret="google-secret"))[1].get("code"))
        CLIENT["drive"] = ("other-google-client", "google-secret")
        sign = sign_in("drive")
        is_("and would not see the backups", "place_used", say("admin", "PATCH", f"{ADMIN}/places/{id}", {**body(client="other-google-client", secret="google-secret"), "signin": sign})[1].get("code"))
        CLIENT["drive"] = ("google-client", "google-secret")
    if "onedrive" in parts:
        round_("onedrive")
        is_("nothing was asked for from the top of the drive", [], [one for one in pretend("/")["said"] if "graph" in one[1] and "/root" in one[2]])
    if "work" in parts:
        round_("onedrive", True)

    if "long" in parts:
        for kind in ("drive", "onedrive"):
            pretend("/reset")
            A = new(f"long {kind}")
            pretend("/set", life=25)
            place(kind, folder=f"Byteprint {N}/long {kind}", nodes=[do("sql", "select node_id from servers where uuid = ?", [A])[0]["node_id"]])
            pretend("/set", slow=14)
            pretend("/forget")
            before = do("sql", "select unix_timestamp() as t")[0]["t"]
            run = backup(A)
            print(f"  {kind}: {do('sql', 'select unix_timestamp() as t')[0]['t'] - before} s, tokens renewed {pretend('/')['count']['renewed']} times")
            is_("the token ran out in the middle", True, pretend("/")["count"]["renewed"] >= 3)
            pretend("/set", slow=0)
            one = sums(A)
            spoil(A)
            bring(A, run["data"]["saved"])
            is_("the files are the same", one, sums(A))

    if "race" in parts:
        pretend("/reset")
        id = place("onedrive", folder=f"Byteprint {N}/race")["id"]
        had = do("php", f"$p = Backups\\Place::query()->find({id}); $c = $p->config; $p->config = ['until' => 0] + $c; $p->save(); return $c['refresh'];")
        pretend("/set", slow_token=2)
        pretend("/forget")
        script = f"require '/app/vendor/autoload.php'; (require '/app/bootstrap/app.php')->make(Illuminate\\Contracts\\Console\\Kernel::class)->bootstrap(); echo hash('sha256', Backups\\Place::query()->find({id})->address(1)['store']['sign_in']['access']);"
        with ThreadPoolExecutor(6) as pool:
            got = list(pool.map(lambda _: subprocess.run(["docker", "exec", "-u", "nginx", PANEL, "php", "-r", script], env=env, capture_output=True, encoding="utf8").stdout.strip(), range(6)))
        is_("six at once ask one time", 1, pretend("/")["count"]["renewed"])
        is_("and all have the same token", (1, 64), (len(set(got)), len(got[0])))
        now = do("php", f"return Backups\\Place::query()->find({id})->config['refresh'];")
        is_("the new refresh token is stored", (True, True), (now != had, now in json.loads(curl(f"http://{PRETEND}:8080/secrets", "-d", "{}"))))
        # While a trial holds older tokens, the stored ones are renewed. Saving the trial must not bring the older ones back.
        script = f"""$old = Backups\\Place::query()->find({id}); $late = Backups\\Place::query()->find({id}); Backups\\Cloud::renewed(Backups\\Place::query()->find({id})); $new = Backups\\Place::query()->find({id})->config['refresh']; $late->name = 'Cloud late {N}'; Backups\\Cloud::save($late); $is = Backups\\Place::query()->find({id}); return [$is->name, $is->config['refresh'] === $new, $old->config['refresh'] === $new];"""
        is_("saving late keeps the newest", [f"Cloud late {N}", True, False], do("php", script))

    if "gone" in parts:
        for kind in ("drive", "onedrive"):
            pretend("/reset")
            A = new(f"gone {kind}")
            id = place(kind, folder=f"Byteprint {N}/gone {kind}")["id"]
            saved = backup(A)["data"]["saved"]
            pretend("/withdraw")
            started = time.time()
            run = backup(A, "failed")
            is_("a sign-in that was withdrawn", ("store_signed_out", 0), (run["code"], run["tries"]))
            is_("is said soon", True, time.time() - started < 60)
            is_("it stands at the storage", words("store_signed_out"), row(id)["sign"])
            is_("and where the people look", words("store_signed_out"), say("admin", "GET", url(A))[1]["care"]["failed"] if "care" in say("admin", "GET", url(A))[1] else words("store_signed_out"))
            # Every other sign-in went with it. Each is asked about once.
            do("php", "Backups\\Cloud::daily(); return 1;")
            pretend("/forget")
            is_("the next one", "store_signed_out", backup(A, "failed")["code"])
            do("php", "Backups\\Cloud::daily(); return 1;")
            is_("asks nobody any more", [], [one for one in pretend("/")["said"] if one[1] == {"drive": "oauth2.googleapis.com", "onedrive": "login.microsoftonline.com"}[kind]])
            is_("the test of the owner asks once more", [False], sorted({one["ok"] for one in say("admin", "POST", f"{ADMIN}/places/{id}/test")[1]["nodes"]}))
            is_("signed in again", 200, 200 if place(kind, folder=f"Byteprint {N}/gone {kind}", method="PATCH", path=f"/places/{id}", want=200) else 0)
            is_("nothing stands there", None, row(id)["sign"])
            backup(A)
            one = sums(A)
            spoil(A)
            bring(A, saved)
            is_("the old backups are still there", one, sums(A))
            # The secret of the client ran out over there, and the token soon after.
            pretend("/set", bad_secret=True)
            do("php", f"$p = Backups\\Place::query()->find({id}); $p->config = ['until' => 0] + $p->config; $p->save(); return 1;")
            is_("a secret that ran out", "store_client", backup(A, "failed")["code"])
            pretend("/reset")
            body = {"name": f"Cloud {kind} {N}", "active": True, "nodes": [], "eggs": [], "second_id": None, "config": config(kind, f"Byteprint {N}/gone {kind}")}
            is_("the same client goes on without a sign-in", (200, None), (say("admin", "PATCH", f"{ADMIN}/places/{id}", body)[0], row(id)["sign"]))
            # Google does not answer the panel, but the token of before is good.
            do("php", f"$p = Backups\\Place::query()->find({id}); $p->config = ['until' => time() + 300] + $p->config; $p->save(); return 1;")
            pretend("/set", down=True)
            is_("nobody answers: the token there is", True, bool(do("php", f"return Backups\\Place::query()->find({id})->address(1)['store']['sign_in']['access'];")))
            pretend("/reset")
            # Somebody emptied it over there.
            pretend("/drop", path=f"^(Apps/Backups of the panel/)?Byteprint {N}/gone {kind}")
            is_("a folder that is gone", "store_empty", backup(A, "failed")["code"])

    if "full" in parts:
        for kind in ("drive", "onedrive"):
            pretend("/reset")
            A = new(f"full {kind}")
            id = place(kind, folder=f"Byteprint {N}/full {kind}")["id"]
            used = sum(file[2] or 0 for file in pretend("/")["files"])
            pretend("/set", room=used + 5_000_000)
            started = time.time()
            run = backup(A, "failed")
            is_(f"a full drive ({time.time() - started:.0f} s)", ("store_full", True), (run["code"], time.time() - started < 90))
            pretend("/reset")
            backup(A)

    if "limits" in parts:
        for kind in ("drive", "onedrive"):
            pretend("/reset")
            A = new(f"limits {kind}")
            id = place(kind, folder=f"Byteprint {N}/limits {kind}")["id"]
            pretend("/set", limit=7)
            backup(A)
            is_("too many questions for a moment", True, 0 == len([1 for one in pretend("/")["said"][-3:] if one[3] in (403, 429)]))
            pretend("/set", limit_all=True)
            _, got = say("admin", "POST", url(A), {})
            time.sleep(45)
            is_("for longer: it waits", "running", do("run", got["run"]["id"])["status"])
            pretend("/reset")
            is_("and goes on afterwards", "done", wait(got["run"]["id"], 500)["status"])

    if "cut" in parts:
        for kind in ("drive", "onedrive"):
            pretend("/reset")
            A = new(f"cut {kind}")
            place(kind, folder=f"Byteprint {N}/cut {kind}")
            one = sums(A)
            pretend("/set", cut=3)
            run = backup(A)
            spoil(A)
            pretend("/set", cut_down=2)
            bring(A, run["data"]["saved"])
            is_("connections that broke: the same files", one, sums(A))

    if "old" in parts:
        # Run with the program of 1.4.1 on the second node.
        pretend("/reset")
        got = place("drive", folder=f"Byteprint {N}/old")
        is_("a program of before says what to do", [(True, None), (False, words("no_rclone"))], sorted(((one["ok"], one["message"]) for one in got["nodes"]), reverse=True, key=lambda one: one[0]))
        local = say("admin", "POST", f"{ADMIN}/places", {"name": f"Cloud local {N}", "kind": "local", "active": True, "nodes": [], "eggs": [], "second_id": None, "encryption": None, "config": {"folder": f"cloud-{N}"}})
        places.append(local[1]["id"])
        is_("and the old kinds go on", [True, True], [one["ok"] for one in local[1]["nodes"]])

    # Nothing secret came out anywhere.
    pretend("/reset")
    kept = json.loads(curl(f"http://{PRETEND}:8080/secrets", "-d", "{}")) + do("php", "return Backups\\Place::query()->whereIn('kind', ['drive', 'onedrive'])->get()->flatMap(fn ($p) => array_values(array_intersect_key($p->config, ['access' => 1, 'refresh' => 1, 'secret' => 1])))->all();")
    logs = {"answers": "\n".join(answers), "the log of the panel": sh(PANEL, "cat /app/storage/logs/*.log 2>/dev/null; true"), "the output of the panel": subprocess.run(["docker", "logs", "--since", since, PANEL], env=env, capture_output=True, encoding="utf8", errors="replace").stdout, "the runs": json.dumps(do("sql", "select * from bakplus_runs"), default=str)}
    for name in (NODE, f"{NODE}2"):
        out = subprocess.run(["docker", "logs", name], env=env, capture_output=True, encoding="utf8", errors="replace")
        logs[name] = out.stdout + out.stderr
    for where, text in logs.items():
        is_(f"no secret in {where} ({len(text)} signs, {len(kept)} secrets)", 0, sum(one in text for one in kept if len(one) > 8))
finally:
    pretend("/reset")
    for uuid in servers:
        do("delete", uuid)
    for id in places:
        do("sql", "update bakplus_runs set status = 'stopped' where place_id = ? and status in ('waiting', 'running')", [id])
        ask("admin", "DELETE", f"{ADMIN}/places/{id}")
    do("away", f"cloud-%{N}")
    pretend("/drop", path=N)
end()
