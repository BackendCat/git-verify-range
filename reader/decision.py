"""Keep exceptions separate from signature results."""

from . import openpgp
from .merge import Replay
from .signatures import Status


def decide(report, history, args, pgp):
    replay = Replay(history.store) if args.allow_clean_merges else None
    report.update(openpgp=pgp[1] if pgp else None,
                  ssh_approved=report["approved"], allow_clean_merges=args.allow_clean_merges,
                  replay_git=replay.version if replay else None)
    for row in report["commits"]:
        node = history.commits[row["oid"]]
        row["accepted"] = row["allowed"]
        if pgp and row["algorithm"] == "openpgp":
            row["gnupg"] = openpgp.verify(pgp, node.evidence)
            row["accepted"] = row["gnupg"]["accepted"]
        if row["accepted"]:
            continue
        if len(node.parents) > 1:
            if replay:
                row["replay"] = replay.compare(node)
                row["accepted"] = row["replay"]["status"] == "clean"
            continue
        if node.bot:
            row["hint"] = "Possible bot update. Review and sign locally with an allowed key."
        elif row["status"] == Status.UNSIGNED or row["algorithm"] == "openpgp":
            row["hint"] = ("Possible web squash, rebase or edit. No allowed author signature. "
                           "Preserve signed commits or review and sign the rewritten commit locally.")

    if not (replay or pgp):
        return
    ancestry = report["ancestor"] or report["allow_non_ancestor"]
    report["approved"] = ancestry and all(row["accepted"] for row in report["commits"])
