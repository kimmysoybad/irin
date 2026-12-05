"""The one-time copy script, run between two throwaway databases on the test server."""
import importlib.util
from pathlib import Path

from .conftest import MONGO_URI

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "migrate_host_mongo.py"
spec = importlib.util.spec_from_file_location("migrate_host_mongo", SCRIPT)
migrate_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migrate_mod)

SRC, DST = "irin_test_src", "irin_test_dst"


def _seed(db):
    from irin.brief import BriefStore
    from irin.tasks import TaskStore

    tasks = TaskStore(db)
    for title in ("one", "two", "three"):
        tasks.add(title)
    tasks.complete(2)
    db["tasks"].delete_one({"task_id": 3})  # a gap: the counter is ahead of the highest id
    BriefStore(db).save("2026-12-01", "old brief", "model", "m", "facts")


def test_copy_keeps_ids_and_counter_and_refuses_second_run(mongo, capsys):
    _seed(mongo[SRC])
    args = ["--source", MONGO_URI, "--target", MONGO_URI, "--db", SRC, "--target-db", DST]
    assert migrate_mod.main(args) == 0
    out = capsys.readouterr().out
    assert "Source before: tasks=2, counters=1, briefs=1" in out
    assert "Target after: tasks=2, counters=1, briefs=1" in out
    src, dst = mongo[SRC], mongo[DST]
    assert sorted(dst["tasks"].distinct("_id")) == sorted(src["tasks"].distinct("_id"))
    assert sorted(dst["tasks"].distinct("task_id")) == [1, 2]
    assert dst["counters"].find_one({"_id": "task_id"})["seq"] == 3
    assert dst["briefs"].find_one({"date": "2026-12-01"})["text"] == "old brief"

    # The next task in the copy gets the old counter + 1.
    from irin.tasks import TaskStore
    assert TaskStore(dst).add("new")["task_id"] == 4

    # A second run refuses; --force merges by _id and is safe to repeat.
    assert migrate_mod.main(args) == 3
    assert migrate_mod.main([*args, "--force"]) == 0
    assert dst["briefs"].count_documents({}) == 1
    assert dst["tasks"].count_documents({}) == 3  # the new task is kept
    assert dst["counters"].find_one({"_id": "task_id"})["seq"] == 4  # never moved backwards


def test_same_database_is_refused(mongo):
    assert migrate_mod.main(["--source", MONGO_URI, "--target", MONGO_URI, "--db", SRC]) == 2
