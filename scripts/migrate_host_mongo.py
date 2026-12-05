"""One-time copy of Irin's data from the old host MongoDB into the Docker MongoDB.

    python scripts/migrate_host_mongo.py --source mongodb://127.0.0.1:27017 --target mongodb://127.0.0.1:27018

Copies the `tasks`, `counters` and `briefs` collections of one database (default `irin`),
keeping every `_id` and `task_id`, so the next new task gets the old highest id + 1.

Safety:
  - It refuses to run if the target already holds tasks or briefs, unless --force is given.
    With --force, documents are upserted by `_id`, so running it again is safe.
  - It never writes to the source.
  - It prints the counts before and after, and checks that the copy matches the source.
Exit code 0 means the copy was verified.
"""
from __future__ import annotations

import argparse
import sys

from pymongo import MongoClient, ReplaceOne
from pymongo.errors import BulkWriteError

COLLECTIONS = ("tasks", "counters", "briefs")


def _counts(db) -> dict:
    return {name: db[name].count_documents({}) for name in COLLECTIONS}


def _show(title: str, counts: dict) -> None:
    print(f"{title}: " + ", ".join(f"{k}={v}" for k, v in counts.items()))


def migrate(source_uri: str, target_uri: str, db_name: str = "irin", force: bool = False,
            timeout_ms: int = 5000, target_db: str | None = None) -> int:
    target_db = target_db or db_name
    if source_uri.rstrip("/") == target_uri.rstrip("/") and db_name == target_db:
        print("Source and target are the same database. Nothing to do.")
        return 2
    src_client = MongoClient(source_uri, serverSelectionTimeoutMS=timeout_ms)
    dst_client = MongoClient(target_uri, serverSelectionTimeoutMS=timeout_ms)
    try:
        src_client.admin.command("ping")
        dst_client.admin.command("ping")
        src, dst = src_client[db_name], dst_client[target_db]

        before_src, before_dst = _counts(src), _counts(dst)
        _show("Source before", before_src)
        _show("Target before", before_dst)
        if (before_dst["tasks"] or before_dst["briefs"]) and not force:
            print("The target already holds tasks or briefs. Refusing to copy. "
                  "Use --force to merge (documents are matched by _id).")
            return 3

        for name in COLLECTIONS:
            docs = list(src[name].find({}))
            if name == "counters":
                # Never move a counter backwards (with --force the target may be ahead).
                for d in docs:
                    current = dst[name].find_one({"_id": d["_id"]}) or {}
                    if (current.get("seq") or 0) > (d.get("seq") or 0):
                        d["seq"] = current["seq"]
            if docs:
                try:
                    dst[name].bulk_write([ReplaceOne({"_id": d["_id"]}, d, upsert=True) for d in docs],
                                         ordered=False)
                except BulkWriteError as exc:
                    # For example, the target already has a brief for the same date with another _id.
                    print(f"{name}: {len(exc.details.get('writeErrors', []))} document(s) could not be "
                          "copied (duplicate task_id or date in the target).")
            print(f"Copied {len(docs)} document(s) into {name}.")

        # The indexes the app expects (it also creates them at startup).
        dst["tasks"].create_index("task_id", unique=True)
        dst["tasks"].create_index([("status", 1), ("due", 1)])
        dst["briefs"].create_index("date", unique=True)

        after_dst = _counts(dst)
        _show("Target after", after_dst)
        problems = []
        for name in COLLECTIONS:
            src_ids = set(src[name].distinct("_id"))
            dst_ids = set(dst[name].distinct("_id"))
            if not src_ids <= dst_ids:
                problems.append(f"{name}: {len(src_ids - dst_ids)} document(s) missing in the target")
            if not force and after_dst[name] != before_src[name]:
                problems.append(f"{name}: source has {before_src[name]}, target has {after_dst[name]}")
        src_task_ids = set(src["tasks"].distinct("task_id"))
        if not src_task_ids <= set(dst["tasks"].distinct("task_id")):
            problems.append("tasks: some task_id values are missing in the target")
        src_counter = (src["counters"].find_one({"_id": "task_id"}) or {}).get("seq")
        dst_counter = (dst["counters"].find_one({"_id": "task_id"}) or {}).get("seq")
        if (dst_counter or 0) < (src_counter or 0) or (not force and src_counter != dst_counter):
            problems.append(f"counters.task_id: source {src_counter}, target {dst_counter}")
        if problems:
            print("Verification FAILED:")
            for p in problems:
                print(f"  - {p}")
            return 1
        print(f"Verified: counts match and the task counter is {dst_counter}. "
              f"The next new task gets id {(dst_counter or 0) + 1}.")
        return 0
    finally:
        src_client.close()
        dst_client.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Copy Irin's tasks, counters and briefs to another MongoDB.")
    parser.add_argument("--source", required=True, help="URI of the old host MongoDB")
    parser.add_argument("--target", required=True, help="URI of the Docker MongoDB")
    parser.add_argument("--db", default="irin", help="database name on both sides (default: irin)")
    parser.add_argument("--target-db", default=None, help="database name on the target, if different")
    parser.add_argument("--force", action="store_true", help="copy even if the target already has data")
    args = parser.parse_args(argv)
    return migrate(args.source, args.target, args.db, args.force, target_db=args.target_db)


if __name__ == "__main__":
    sys.exit(main())
