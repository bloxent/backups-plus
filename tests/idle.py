"""What the panel's scheduler starts: nothing on an idle panel, and everything that waits, also after a cut."""
from stage import *

waits = lambda: do("php", "return \\Backups\\TickCommand::waits();")


def every_minute():
    A = new("idle")
    sh(NODE, f"echo hello > '{folder(A)}/a.txt'")
    backup(A)
    time.sleep(5)
    tick()
    do("php", "foreach (['hour' => 3500, 'day' => 86000] as $k => $s) \\Illuminate\\Support\\Facades\\Cache::put(\"bakplus:$k\", true, $s); return 1;")
    do("sql", "update bakplus_cares set looked_at = utc_timestamp(), next_at = null where gone_at is null")
    is_("nothing to do", False, waits())
    took = do("php", "$t = microtime(true); for ($i = 0; $i < 20; $i++) \\Backups\\TickCommand::waits(); return round((microtime(true) - $t) * 50, 1);")
    print("   one question takes", took, "ms")
    # What asks a node is not done by the scheduler's own process: it is put in the queue, and only when there is something to ask.
    asked = lambda: do("php", "config(['cache.default' => 'array']); \\Illuminate\\Support\\Facades\\Queue::fake(); \\Illuminate\\Support\\Facades\\Artisan::call('backups-plus:tick'); return \\Illuminate\\Support\\Facades\\Queue::pushed(\\Backups\\Asking::class)->count();")
    do("sql", "update bakplus_cares set looked_at = date_sub(utc_timestamp(), interval 2 day) where gone_at is null")
    is_("a look that is due goes to the queue", 1, asked())
    is_("and is not done at once", 1, do("sql", "select count(*) n from bakplus_cares where uuid = ? and looked_at < date_sub(utc_timestamp(), interval 1 day)", [A])[0]["n"])
    do("sql", "update bakplus_cares set looked_at = utc_timestamp() where gone_at is null")
    is_("nothing to ask, nothing queued", 0, asked())
    said = lambda: sh(PANEL, "cd /app && php artisan schedule:run 2>&1 | grep -c backups-plus:tick || true").strip()
    is_("the scheduler starts nothing", "0", said())
    care = lambda change: do("sql", f"update bakplus_cares set {change} where uuid = ?", [A])
    for name, on, off in (("a plan is due", "next_at = date_sub(utc_timestamp(), interval 1 minute)", "next_at = null"), ("rules begin to count", "rules_from = date_sub(utc_timestamp(), interval 1 minute)", "rules_from = null"), ("nobody looked for a day", "looked_at = date_sub(utc_timestamp(), interval 2 day)", "looked_at = utc_timestamp()")):
        care(on)
        is_(name, True, waits())
        care(off)
        is_(f"{name}: over", False, waits())
    care("next_at = date_sub(utc_timestamp(), interval 1 minute), plan = '{\"kind\":\"daily\",\"at\":\"04:00\",\"zone\":\"UTC\"}'")
    began = time.time()
    count = lambda: do("sql", "select count(*) n from bakplus_backups where uuid = ?", [A])[0]["n"]
    while time.time() - began < 150 and count() < 2:
        time.sleep(2)
    is_("the panel's own clock makes the planned backup", 2, count())
    print("   after", round(time.time() - began), "s")
    # Cut off: it says it runs, but nobody works on it.
    sh(NODE, f"echo more > '{folder(A)}/a.txt'")
    status, got = ask("admin", "POST", url(A), {})
    do("sql", "update bakplus_runs set beat_at = date_sub(utc_timestamp(), interval 10 minute) where id = ? and status = 'running'", [got["run"]["id"]])
    is_("a run that was cut off", True, waits() or wait(got["run"]["id"])["status"] == "done")
    is_("and it is finished", "done", wait(got["run"]["id"])["status"])


play([("every minute", every_minute)])
