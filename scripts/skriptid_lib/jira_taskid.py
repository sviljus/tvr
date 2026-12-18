"""Check, create and evidence Jira EPICs and tasks written for LLM agents (docs/harness/19-jira-taskid.md).

Subcommands:
  lint      offline check of a JSON spec against the 19 section 6 checklist
  create    lint, then create the EPIC and its tasks in Jira (dry run unless --execute)
  evidence  verify commit + PR + CI for a task and print (or post with --execute) the evidence block

Everything project specific is a flag or a JIRA_* environment variable. The token comes only from JIRA_TOKEN.
Fail-closed: a spec with any problem creates nothing; evidence without all four parts is refused.
The script never closes an acceptance criterion and never changes an issue status: a second party does that (19 section 2).
"""
import argparse
import base64
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request

ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,30}$")
AC_RE = re.compile(r"^AC-\d+$")
TASK_RE = re.compile(r"^T\d+$")
SHA_RE = re.compile(r"^[0-9a-f]{7,40}$")
KEY_RE = re.compile(r"^[A-Z][A-Z0-9]+-\d+$")
PR_URL_RE = re.compile(r"^https://[^/]+/([^/]+/[^/]+)/pull/\d+")
VAGUE_RE = re.compile(r"\b(sobiv\w*|kiire\w*|korralik\w*|vajadusel|jne|hästi)\b", re.I)
SECRET_RES = (
    re.compile(r"(token|password|parool|secret|api[_-]?key)\s*[:=]\s*\S+", re.I),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY"),
)


class ToolError(Exception):
    """A rule refused the input or a step failed; the message is shown to the user."""


def system_runner(cmd):
    """Run a command; return (returncode, stdout, stderr). Tests replace this."""
    done = subprocess.run(cmd, capture_output=True, text=True)
    return done.returncode, done.stdout.strip(), done.stderr.strip()


def system_http(method, url, headers, body):
    """Send one HTTP request; return (status, parsed JSON or None). Tests replace this."""
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read()
            return response.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as error:
        return error.code, None


# ---------------------------------------------------------------- lint

def _text(value):
    return isinstance(value, str) and value.strip() != ""


def _list(value):
    return isinstance(value, list) and len(value) > 0


def _links(items, where, problems):
    if not _list(items):
        problems.append(f"{where}: Confluence'i viited puuduvad")
        return
    for number, link in enumerate(items, 1):
        ok = isinstance(link, dict) and str(link.get("url", "")).startswith("https://") and _text(link.get("note"))
        if not ok:
            problems.append(f"{where}: viide {number} vajab https:// URL-i ja märget (mida sealt lugeda)")


def _acs(items, where, problems, need_negative):
    ids = []
    if not _list(items):
        problems.append(f"{where}: AC-d puuduvad")
        return ids
    for ac in items:
        ac = ac if isinstance(ac, dict) else {}
        ac_id = str(ac.get("id", ""))
        if not AC_RE.match(ac_id):
            problems.append(f"{where}: AC id {ac_id!r} peab olema kujul AC-<number>")
        elif ac_id in ids:
            problems.append(f"{where}: AC id {ac_id} kordub")
        ids.append(ac_id)
        if not _text(ac.get("text")):
            problems.append(f"{where} {ac_id}: tekst puudub")
        elif VAGUE_RE.search(ac["text"]):
            problems.append(f"{where} {ac_id}: ebamäärane sõna {VAGUE_RE.search(ac['text']).group(0)!r}, kirjuta kontrollitav väide")
        if not _text(ac.get("example")):
            problems.append(f"{where} {ac_id}: näide (sisend -> väljund) puudub")
    if need_negative and not any(isinstance(a, dict) and a.get("negative") is True for a in items):
        problems.append(f"{where}: vähemalt üks AC peab olema negatiivne juhtum (\"negative\": true)")
    return ids


def _lint_epic(epic, problems):
    if not isinstance(epic, dict):
        problems.append("epic: puudub")
        return []
    for field in ("summary", "goal", "why"):
        if not _text(epic.get(field)):
            problems.append(f"epic: {field} puudub")
    _links(epic.get("context"), "epic", problems)
    for field in ("scope_in", "scope_out"):
        if not _list(epic.get(field)):
            problems.append(f"epic: {field} puudub")
    return _acs(epic.get("acs"), "epic", problems, need_negative=False)


def _lint_task(task, epic_acs, problems):
    where = f"task {task.get('id', '?')}"
    if not TASK_RE.match(str(task.get("id", ""))):
        problems.append(f"{where}: id peab olema kujul T<number>")
    for field in ("summary", "context"):
        if not _text(task.get(field)):
            problems.append(f"{where}: {field} puudub")
    covers = task.get("covers")
    if not _list(covers):
        problems.append(f"{where}: covers puudub (iga task katab vähemalt ühe EPIC-i AC)")
        covers = []
    for ac_id in covers:
        if ac_id not in epic_acs:
            problems.append(f"{where}: covers viitab tundmatule AC-le {ac_id!r}")
    _links(task.get("confluence"), where, problems)
    prerequisites = task.get("prerequisites")
    if not isinstance(prerequisites, list):
        problems.append(f"{where}: prerequisites puudub (tühi loend on lubatud)")
    else:
        for item in prerequisites:
            if not (isinstance(item, dict) and _text(item.get("what")) and _text(item.get("check"))):
                problems.append(f"{where}: eeldus vajab välju what ja check")
    for field in ("scope_in", "scope_out"):
        if not _list(task.get(field)):
            problems.append(f"{where}: {field} puudub")
    impl = task.get("implementation")
    if not (isinstance(impl, dict) and _text(impl.get("component")) and _list(impl.get("files")) and _text(impl.get("notes"))):
        problems.append(f"{where}: implementation vajab välju component, files ja notes")
    _acs(task.get("acs"), where, problems, need_negative=True)
    testing = task.get("testing")
    if not (_list(testing) and all(isinstance(t, dict) and _text(t.get("what")) and _text(t.get("command"))
                                   and _text(t.get("expected")) for t in testing)):
        problems.append(f"{where}: testing vajab kirjeid what, command, expected")
    if not isinstance(task.get("open_questions"), list):
        problems.append(f"{where}: open_questions puudub (tühi loend on lubatud)")


def _find_cycle(graph):
    state = {}

    def visit(node):
        state[node] = 1
        for nxt in graph.get(node, ()):
            if state.get(nxt) == 1 or (state.get(nxt) is None and visit(nxt)):
                return True
        state[node] = 2
        return False

    return any(state.get(n) is None and visit(n) for n in graph)


def lint(spec):
    """Return a list of problems; an empty list means the spec follows 19 section 6."""
    problems = []
    if not isinstance(spec, dict):
        return ["spec peab olema JSON objekt"]
    if not ID_RE.match(str(spec.get("id", ""))):
        problems.append("spec: id peab olema väiketähed, numbrid ja sidekriipsud (kuni 31 märki)")
    epic_acs = _lint_epic(spec.get("epic"), problems)
    tasks = spec.get("tasks")
    if not _list(tasks):
        problems.append("spec: taskid puuduvad (EPIC ilma taskideta ei ole lubatud)")
        tasks = []
    covered, graph, seen = set(), {}, []
    for task in tasks:
        if not isinstance(task, dict):
            problems.append("spec: task peab olema objekt")
            continue
        if task.get("id") in seen:
            problems.append(f"task {task.get('id')}: id kordub")
        seen.append(task.get("id"))
        _lint_task(task, epic_acs, problems)
        covered.update(c for c in task.get("covers") or [] if isinstance(c, str))
        graph[task.get("id")] = list(task.get("blocked_by") or [])
    for ac_id in epic_acs:
        if ac_id not in covered:
            problems.append(f"epic {ac_id}: ükski task ei kata seda AC-d")
    for node, blockers in graph.items():
        for blocker in blockers:
            if blocker == node or blocker not in graph:
                problems.append(f"task {node}: blocked_by {blocker!r} on tundmatu või ta ise")
    if _find_cycle({k: [b for b in v if b in graph] for k, v in graph.items()}):
        problems.append("spec: blocked_by sõltuvustes on tsükkel")
    if any(rx.search(json.dumps(spec, ensure_ascii=False)) for rx in SECRET_RES):
        problems.append("spec: leitud saladusele sarnane tekst (token, parool, võti); eemalda see (04)")
    return problems


# ---------------------------------------------------------------- render (Jira wiki markup)

def _bullets(items):
    return "\n".join(f"* {item}" for item in items) or "* -"


def _links_md(links):
    return _bullets(f"{link['url']} - {link['note']}" for link in links)


def _ac_lines(acs):
    return _bullets(f"{ac['id']}{' (negatiivne)' if ac.get('negative') else ''}: {ac['text']} Näide: {ac['example']}" for ac in acs)


def render_epic(spec):
    epic = spec["epic"]
    return "\n\n".join([
        f"h2. Eesmärk\n{epic['goal']}",
        f"h2. Miks\n{epic['why']}",
        f"h2. Kontekst ja viited\n{_links_md(epic['context'])}",
        f"h2. Ulatus\nSees:\n{_bullets(epic['scope_in'])}\nVäljas:\n{_bullets(epic['scope_out'])}",
        f"h2. AC-d (suletakse ainult tõendiga, 19 §2)\n{_ac_lines(epic['acs'])}",
        f"h2. Riskid\n{_bullets(epic.get('risks') or [])}",
    ])


def render_task(spec, task, epic_key):
    impl = task["implementation"]
    prereq = _bullets(f"{p['what']} - kontroll: {p['check']}" for p in task["prerequisites"])
    testing = _bullets(f"{t['what']} - käsk: {{{{{t['command']}}}}} - oodatav: {t['expected']}" for t in task["testing"])
    dod = "Kehtib kogu 06 §5." + "".join(f"\n* {item}" for item in task.get("dod_extra") or [])
    return "\n\n".join([
        f"EPIC: {epic_key}. Katab: {', '.join(task['covers'])}.",
        f"h2. Kontekst (miks)\n{task['context']}",
        f"h2. Confluence'i viited\n{_links_md(task['confluence'])}",
        f"h2. Eeldused\n{prereq}",
        f"h2. Ulatus\nTeha:\n{_bullets(task['scope_in'])}\nMitte teha:\n{_bullets(task['scope_out'])}",
        f"h2. Teostusjuhis\n* Komponent: {impl['component']}\n* Failid: {', '.join(impl['files'])}\n{impl['notes']}",
        f"h2. AC-d\n{_ac_lines(task['acs'])}",
        f"h2. DoD\n{dod}",
        f"h2. Testimine\n{testing}",
        f"h2. Avatud küsimused\n{_bullets(task['open_questions']) if task['open_questions'] else 'Puuduvad'}",
        "h2. Tõend (täidetakse pärast PR-i; ilma selleta ei ole Done)\n"
        "* Commit: -\n* PR: -\n* CI: -\n* Kontroll: -",
    ])


# ---------------------------------------------------------------- Jira client

class Jira:
    def __init__(self, base, token, email, http):
        if not base.startswith("https://"):
            raise ToolError("--base peab algama https://")
        if not token:
            raise ToolError("JIRA_TOKEN puudub (tokenit ei küsita ega prindita; sea keskkonnamuutuja ise)")
        self.base = base.rstrip("/")
        self.http = http
        if email:
            auth = "Basic " + base64.b64encode(f"{email}:{token}".encode()).decode()
        else:
            auth = "Bearer " + token
        self.headers = {"Authorization": auth, "Content-Type": "application/json", "Accept": "application/json"}

    def call(self, method, path, body=None):
        status, data = self.http(method, self.base + path, self.headers, body)
        if status >= 300:
            raise ToolError(f"Jira {method} {path} ebaõnnestus: HTTP {status}")
        return data

    def find(self, project, label):
        jql = urllib.request.quote(f'project = "{project}" AND labels = "{label}"')
        data = self.call("GET", f"/rest/api/2/search?jql={jql}&fields=key&maxResults=1")
        issues = (data or {}).get("issues") or []
        return issues[0]["key"] if issues else None

    def issue(self, fields):
        data = self.call("POST", "/rest/api/2/issue", {"fields": fields})
        return data["key"]


def plan_items(spec):
    """Return [(item id, label, issue type kind, summary)] for the EPIC and every task."""
    prefix = f"jira-{spec['id']}"
    items = [("epic", f"{prefix}-epic", "epic", spec["epic"]["summary"])]
    items += [(t["id"], f"{prefix}-{t['id'].lower()}", "task", t["summary"]) for t in spec["tasks"]]
    return items


def create(spec, args, http, out):
    problems = lint(spec)
    if problems:
        raise ToolError("Spec ei läbinud kontrolli, midagi ei loodud:\n" + "\n".join(f"- {p}" for p in problems))
    items = plan_items(spec)
    if not args.execute:
        out(f"[kuivjooks] projekt {args.project or '(puudub)'}: loon {len(items)} issue't:")
        for item_id, label, kind, summary in items:
            out(f"  {kind:5} {item_id:5} silt {label}: {summary}")
        out("Käivita --execute (vajab JIRA_TOKEN, --base, --project).")
        return 0
    if not args.project or not args.base:
        raise ToolError("--execute vajab --base ja --project (või JIRA_BASE, JIRA_PROJECT)")
    jira = Jira(args.base, os.environ.get("JIRA_TOKEN", ""), os.environ.get("JIRA_EMAIL", ""), http)
    keys, created = {}, set()
    for item_id, label, kind, summary in items:
        existing = jira.find(args.project, label)
        if existing:
            out(f"Olemas: {item_id} -> {existing}")
            keys[item_id] = existing
            continue
        fields = {"project": {"key": args.project}, "summary": summary, "labels": [label]}
        if kind == "epic":
            fields["issuetype"] = {"name": args.epic_type}
            fields["description"] = render_epic(spec)
            if args.epic_name_field:
                fields[args.epic_name_field] = summary
        else:
            task = next(t for t in spec["tasks"] if t["id"] == item_id)
            fields["issuetype"] = {"name": args.task_type}
            fields["description"] = render_task(spec, task, keys["epic"])
            if args.epic_link_field:
                fields[args.epic_link_field] = keys["epic"]
            else:
                fields["parent"] = {"key": keys["epic"]}
        keys[item_id] = jira.issue(fields)
        created.add(item_id)
        out(f"Loodud: {item_id} -> {keys[item_id]}")
    for task in spec["tasks"]:
        if task["id"] not in created:
            continue
        for blocker in task.get("blocked_by") or []:
            jira.call("POST", "/rest/api/2/issueLink", {
                "type": {"name": "Blocks"},
                "inwardIssue": {"key": keys[task["id"]]},
                "outwardIssue": {"key": keys[blocker]},
            })
            out(f"Seos: {keys[blocker]} blokeerib {keys[task['id']]}")
    return 0


# ---------------------------------------------------------------- evidence

def _gh_json(runner, cmd):
    code, stdout, stderr = runner(cmd)
    if code != 0:
        raise ToolError(f"{' '.join(cmd[:3])} ebaõnnestus: {stderr[:300]}")
    try:
        return json.loads(stdout)
    except ValueError:
        raise ToolError(f"{' '.join(cmd[:3])}: vastus ei ole JSON")


def evidence(args, runner, http, out):
    """Verify the four evidence parts (19 section 2) and print or post the block."""
    if not SHA_RE.match(args.commit or ""):
        raise ToolError("--commit peab olema SHA (7-40 kuueteistkümnendmärki)")
    if not (args.check or "").strip():
        raise ToolError("--check puudub: kirjuta käsk -> tulemus või testi nimi, mis tõestab AC")
    if args.task and not KEY_RE.match(args.task):
        raise ToolError("--task peab olema Jira võti, nt PRJ-123")
    pr = _gh_json(runner, ["gh", "pr", "view", str(args.pr), "--json", "state,reviewDecision,commits,url,title"])
    match = PR_URL_RE.match(pr.get("url", ""))
    if not match:
        raise ToolError("PR URL-ist ei saa repot kindlaks teha")
    repo = args.repo or match.group(1)
    full = next((c["oid"] for c in pr.get("commits", []) if c.get("oid", "").startswith(args.commit)), None)
    if not full:
        raise ToolError(f"Commit {args.commit} ei kuulu PR-i {args.pr}")
    if pr.get("state") != "MERGED" and pr.get("reviewDecision") != "APPROVED":
        raise ToolError(f"PR {args.pr} ei ole merge'itud ega APPROVED (state={pr.get('state')})")
    runs = _gh_json(runner, ["gh", "api", f"repos/{repo}/commits/{full}/check-runs"]).get("check_runs", [])
    bad = [r.get("name", "?") for r in runs if r.get("conclusion") not in ("success", "skipped", "neutral")]
    if not runs or bad:
        raise ToolError("CI ei ole roheline sellel commit'il: " + (", ".join(bad) if bad else "kontrolle ei leitud"))
    if args.task:
        message = _gh_json(runner, ["gh", "api", f"repos/{repo}/commits/{full}"]).get("commit", {}).get("message", "")
        if args.task not in message and args.task not in pr.get("title", ""):
            raise ToolError(f"Commit'i sõnum ega PR-i pealkiri ei viita taskile {args.task}")
    block = (f"h2. Tõend\n* Commit: {full}\n* PR: {pr['url']} ({pr.get('state')})\n"
             f"* CI: https://github.com/{repo}/commit/{full}/checks ({len(runs)} kontrolli, kõik rohelised)\n"
             f"* Kontroll: {args.check.strip()}")
    out(block)
    if not args.execute:
        out("[kuivjooks] kommentaari ei postitatud. Lisa --execute ja --task <võti>.")
        return 0
    if not args.task or not args.base:
        raise ToolError("--execute vajab --task ja --base (või JIRA_BASE)")
    jira = Jira(args.base, os.environ.get("JIRA_TOKEN", ""), os.environ.get("JIRA_EMAIL", ""), http)
    jira.call("POST", f"/rest/api/2/issue/{args.task}/comment", {"body": block})
    out(f"Tõend postitatud: {args.task}. AC-d ei sulgunud: seda teeb teine osapool (19 §2).")
    return 0


# ---------------------------------------------------------------- cli

def build_parser():
    env = os.environ.get
    parser = argparse.ArgumentParser(prog="jira_taskid.py", description="Jira EPIC ja taskid LLM-i jaoks (docs/harness/19-jira-taskid.md).")
    sub = parser.add_subparsers(dest="command", required=True)
    lint_p = sub.add_parser("lint", help="kontrolli spec-faili (võrguta)")
    lint_p.add_argument("spec")
    create_p = sub.add_parser("create", help="loo EPIC ja taskid; vaikimisi kuivjooks")
    create_p.add_argument("spec")
    create_p.add_argument("--base", default=env("JIRA_BASE", ""), help="https://<host>")
    create_p.add_argument("--project", default=env("JIRA_PROJECT", ""))
    create_p.add_argument("--epic-type", default=env("JIRA_EPIC_TYPE", "Epic"))
    create_p.add_argument("--task-type", default=env("JIRA_TASK_TYPE", "Task"))
    create_p.add_argument("--epic-link-field", default=env("JIRA_EPIC_LINK_FIELD", ""), help="nt customfield_10014; vaikimisi parent")
    create_p.add_argument("--epic-name-field", default=env("JIRA_EPIC_NAME_FIELD", ""), help="nt customfield_10011, kui projekt nõuab")
    create_p.add_argument("--execute", action="store_true")
    ev = sub.add_parser("evidence", help="kontrolli tõend (commit, PR, CI) ja trüki; --execute postitab kommentaari")
    ev.add_argument("--pr", required=True, type=int)
    ev.add_argument("--commit", required=True)
    ev.add_argument("--check", default="", help="käsk -> tulemus, mis tõestab AC")
    ev.add_argument("--task", default="")
    ev.add_argument("--repo", default="", help="owner/name; vaikimisi PR-i URL-ist")
    ev.add_argument("--base", default=env("JIRA_BASE", ""))
    ev.add_argument("--execute", action="store_true")
    return parser


def load_spec(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError) as error:
        raise ToolError(f"Spec-faili {path} ei saa lugeda: {error}")


def main(argv, runner=system_runner, http=system_http, out=print):
    args = build_parser().parse_args(argv)
    try:
        if args.command == "evidence":
            return evidence(args, runner, http, out)
        spec = load_spec(args.spec)
        if args.command == "lint":
            problems = lint(spec)
            for problem in problems:
                out(f"FAIL {problem}")
            if not problems:
                out("OK spec vastab 19 §6 kontrollnimekirjale")
            return 1 if problems else 0
        return create(spec, args, http, out)
    except ToolError as error:
        out(f"VIGA: {error}")
        return 1
